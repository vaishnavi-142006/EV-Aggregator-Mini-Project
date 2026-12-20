from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.auth import User
from app.models.booking import Booking
from app.models.host import Host
from app.models.station import ChargingStation, Favorite
from app.models.vehicle import Vehicle
from app.services.calculator_service import compute_charging_metrics
from app.services.station_service import DAVANAGERE_LAT, DAVANAGERE_LON, serialize_station
from app.utils.geo import haversine_km, mask_coordinates

WEIGHTS = {
    "distance": 0.25,
    "price": 0.20,
    "availability": 0.20,
    "speed": 0.15,
    "rating": 0.10,
    "renewable": 0.10,
}


def recommend_stations(
    db: Session,
    user: User,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    vehicle_id: Optional[int] = None,
    prefer_solar: bool = False,
    preloaded_vehicles: Optional[List[Vehicle]] = None,
    preloaded_unlocked_ids: Optional[set[int]] = None,
    collect_station_map: Optional[Dict[int, ChargingStation]] = None,
) -> Dict[str, Any]:
    ref_lat = lat if lat is not None else DAVANAGERE_LAT
    ref_lon = lon if lon is not None else DAVANAGERE_LON

    vehicle = None
    if preloaded_vehicles is not None:
        if vehicle_id:
            vehicle = next((v for v in preloaded_vehicles if v.id == vehicle_id), None)
        elif preloaded_vehicles:
            vehicle = preloaded_vehicles[0]
    else:
        if vehicle_id:
            vehicle = (
                db.query(Vehicle)
                .filter(
                    Vehicle.id == vehicle_id, Vehicle.user_id == user.id, Vehicle.is_deleted.is_(False)
                )
                .first()
            )
        if not vehicle:
            vehicle = (
                db.query(Vehicle)
                .filter(Vehicle.user_id == user.id, Vehicle.is_deleted.is_(False))
                .order_by(Vehicle.is_primary.desc())
                .first()
            )

    stations = (
        db.query(ChargingStation)
        .join(Host, ChargingStation.host_id == Host.id)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.connectors),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(
            ChargingStation.is_deleted.is_(False),
            ChargingStation.is_active.is_(True),
            ChargingStation.availability_status.in_(["available", "busy"]),
            Host.verification_status == "approved",
            Host.user.has(
                User.is_active.is_(True) & User.is_suspended.is_(False) & User.is_deleted.is_(False)
            ),
        )
        .all()
    )

    if collect_station_map is not None:
        for s in stations:
            collect_station_map[s.id] = s

    fav_ids = {r[0] for r in db.query(Favorite.station_id).filter(Favorite.user_id == user.id).all()}
    if preloaded_unlocked_ids is not None:
        unlocked_ids = preloaded_unlocked_ids
    else:
        unlocked_ids = {
            r[0]
            for r in db.query(Booking.station_id)
            .filter(
                Booking.user_id == user.id,
                Booking.status.in_(["accepted", "charging", "completed", "paid"]),
            )
            .all()
        }

    eligible: List[dict] = []
    v_connectors = [c.strip().lower() for c in vehicle.supported_connectors.split(",")] if vehicle else []
    for s in stations:
        if vehicle:
            supported_v = [v.strip().lower() for v in s.supported_vehicles.split(",")]
            if vehicle.vehicle_category.lower() not in supported_v:
                continue
            has_conn = any(
                c.connector_type.lower() in v_connectors and c.status == "available" for c in s.connectors
            )
            if not has_conn:
                continue
        else:
            if not any(c.status == "available" for c in s.connectors):
                continue

        pos = (float(s.latitude), float(s.longitude))
        if s.property_type != "public" and s.id not in unlocked_ids:
            pos = mask_coordinates(*pos)
        dist = haversine_km(ref_lat, ref_lon, *pos)
        eff_power = (
            min(s.power_rating_kw, vehicle.max_charging_power_kw) if vehicle else s.power_rating_kw
        )
        usable = max(
            c.max_power_kw
            for c in s.connectors
            if c.status == "available" and (not vehicle or c.connector_type.lower() in v_connectors)
        )
        eff_power = min(eff_power, usable)
        est_minutes = None
        est_cost = None
        if vehicle and vehicle.target_battery_pct > vehicle.current_battery_pct:
            m = compute_charging_metrics(
                battery_capacity_kwh=vehicle.battery_capacity_kwh,
                current_pct=vehicle.current_battery_pct,
                target_pct=vehicle.target_battery_pct,
                vehicle_max_power_kw=vehicle.max_charging_power_kw,
                charger_power_kw=eff_power,
                price_per_kwh=s.price_per_kwh,
                consumption_kwh_per_km=vehicle.energy_consumption_kwh_per_km,
            )
            est_minutes = m["estimated_minutes"]
            est_cost = float(m["estimated_cost_inr"])

        eligible.append(
            {
                "station": s,
                "distance_km": dist,
                "price": float(s.price_per_kwh),
                "power": float(eff_power),
                "rating": float(s.average_rating or 0),
                "is_available": s.availability_status == "available",
                "wait_minutes": None,  # No measured queue feed.
                "has_solar": bool(s.has_solar),
                "est_minutes": est_minutes,
                "est_cost_inr": round(est_cost, 2) if est_cost is not None else None,
            }
        )

    if not eligible:
        return {
            "algorithm_type": "explainable_weighted_rule_based",
            "note": "No compatible available stations found for the selected vehicle.",
            "weights": WEIGHTS,
            "categories": {},
            "recommendations": [],
        }

    max_dist = max(e["distance_km"] for e in eligible) or 1.0
    min_dist = min(e["distance_km"] for e in eligible)
    max_price = max(e["price"] for e in eligible) or 1.0
    min_price = min(e["price"] for e in eligible)
    max_power = max(e["power"] for e in eligible) or 1.0
    min_power = min(e["power"] for e in eligible)

    scored_items = []
    for e in eligible:
        s = e["station"]
        dist_norm = (
            1.0 if max_dist == min_dist else 1.0 - ((e["distance_km"] - min_dist) / (max_dist - min_dist))
        )
        price_norm = (
            1.0 if max_price == min_price else 1.0 - ((e["price"] - min_price) / (max_price - min_price))
        )
        avail_norm = 1.0 if e["is_available"] else 0.35
        speed_norm = 1.0 if max_power == min_power else (e["power"] - min_power) / (max_power - min_power)
        rating_norm = (e["rating"] / 5.0) if e["rating"] > 0 else 0.65
        solar_norm = 1.0 if e["has_solar"] else 0.0

        score = (
            WEIGHTS["distance"] * dist_norm
            + WEIGHTS["price"] * price_norm
            + WEIGHTS["availability"] * avail_norm
            + WEIGHTS["speed"] * speed_norm
            + WEIGHTS["rating"] * rating_norm
            + WEIGHTS["renewable"] * solar_norm
        )
        if prefer_solar and e["has_solar"]:
            score = min(1.0, score + 0.08)

        reasons = []
        if dist_norm >= 0.75:
            reasons.append(f"Close to you ({e['distance_km']} km away)")
        if price_norm >= 0.75:
            reasons.append(f"Competitive tariff (INR {e['price']}/kWh)")
        if e["is_available"]:
            reasons.append("Listed as available. Check live slots before booking.")
        if speed_norm >= 0.7:
            reasons.append(f"Fast effective charging ({e['power']} kW)")
        if e["has_solar"]:
            reasons.append("Solar-powered clean energy station")
        if e["rating"] >= 4.2:
            reasons.append(f"Highly rated ({e['rating']}/5)")
        if not reasons:
            reasons.append("Compatible and verified charging option")

        dto = serialize_station(
            db,
            s,
            viewer=user,
            ref_lat=ref_lat,
            ref_lon=ref_lon,
            favorite_ids=fav_ids,
            unlocked_station_ids=unlocked_ids,
        )
        scored_items.append(
            {
                "station": dto.model_dump(mode="json"),
                "score": round(score * 100, 1),
                "estimated_minutes": e["est_minutes"],
                "estimated_cost_inr": e["est_cost_inr"],
                "wait_minutes": e["wait_minutes"],
                "reasons": reasons,
                "factor_scores": {
                    "distance": round(dist_norm * 100, 1),
                    "price": round(price_norm * 100, 1),
                    "availability": round(avail_norm * 100, 1),
                    "speed": round(speed_norm * 100, 1),
                    "rating": round(rating_norm * 100, 1),
                    "renewable": round(solar_norm * 100, 1),
                },
            }
        )

    scored_items.sort(key=lambda x: -x["score"])
    eco_candidates = [x for x in scored_items if x["station"]["has_solar"]]

    categories = {
        "best_overall": scored_items[0],
        "nearest": min(
            scored_items,
            key=lambda x: (
                x["station"]["distance_km"] if x["station"]["distance_km"] is not None else 9999
            ),
        ),
        "cheapest": min(scored_items, key=lambda x: float(x["station"]["price_per_kwh"])),
        "fastest": max(scored_items, key=lambda x: float(x["station"]["power_rating_kw"])),
        "eco_friendly": eco_candidates[0] if eco_candidates else scored_items[0],
        "best_rated": max(scored_items, key=lambda x: float(x["station"]["average_rating"])),
    }

    return {
        "algorithm_type": "explainable_weighted_rule_based",
        "note": "Weighted multi-factor scoring over verified, compatible stations (not a trained ML black-box model).",
        "weights": WEIGHTS,
        "vehicle_used": f"{vehicle.manufacturer} {vehicle.model}" if vehicle else None,
        "categories": categories,
        "recommendations": scored_items,
    }
