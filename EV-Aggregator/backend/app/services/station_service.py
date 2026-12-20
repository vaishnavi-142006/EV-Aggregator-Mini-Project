from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, Set

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.models.auth import Role, User
from app.models.booking import Booking, ChargingSession
from app.models.finance import PricingSetting
from app.models.host import Host
from app.models.station import ChargerAvailability, ChargerConnector, ChargingStation, Favorite
from app.schemas.station import (
    AvailabilityRuleInput,
    AvailabilityRuleResponse,
    ConnectorResponse,
    PublicPlatformStats,
    StationCreateRequest,
    StationResponse,
    StationUpdateRequest,
)
from app.utils.geo import haversine_km, mask_coordinates

DAVANAGERE_LAT = 14.4644
DAVANAGERE_LON = 75.9218


def _can_view_exact_address(
    db: Session,
    station: ChargingStation,
    viewer: Optional[User],
    unlocked_station_ids: Optional[Set[int]] = None,
) -> bool:
    if station.property_type == "public":
        return True
    if not viewer:
        return False
    role_name = viewer.role.name if viewer.role else ""
    if role_name == "admin":
        return True
    if station.host and station.host.user_id == viewer.id:
        return True
    if unlocked_station_ids is not None:
        return station.id in unlocked_station_ids
    has_active_booking = (
        db.query(Booking.id)
        .filter(
            Booking.station_id == station.id,
            Booking.user_id == viewer.id,
            Booking.status.in_(["accepted", "charging", "completed", "paid"]),
        )
        .first()
    )
    return has_active_booking is not None


def serialize_station(
    db: Session,
    station: ChargingStation,
    viewer: Optional[User] = None,
    ref_lat: Optional[float] = None,
    ref_lon: Optional[float] = None,
    favorite_ids: Optional[Set[int]] = None,
    unlocked_station_ids: Optional[Set[int]] = None,
) -> StationResponse:
    exact_allowed = _can_view_exact_address(db, station, viewer, unlocked_station_ids)
    raw_lat = float(station.latitude)
    raw_lon = float(station.longitude)

    if exact_allowed:
        out_lat, out_lon = raw_lat, raw_lon
        out_address = station.address
        masked = False
    else:
        out_lat, out_lon = mask_coordinates(raw_lat, raw_lon)
        out_address = f"{station.approx_area}, {station.city} (Exact address shared after booking approval)"
        masked = True

    dist = None
    if ref_lat is not None and ref_lon is not None:
        dist = haversine_km(ref_lat, ref_lon, out_lat, out_lon)

    host_user_name = "Demo Host" if station.is_demo_sample else "Charging Host"
    if station.host:
        if station.host.business_name:
            host_user_name = station.host.business_name
        elif station.host.user and station.host.user.profile:
            host_user_name = station.host.user.profile.full_name

    is_owner_or_admin = bool(
        viewer
        and (
            (viewer.role and viewer.role.name == "admin")
            or (station.host and station.host.user_id == viewer.id)
        )
    )

    return StationResponse(
        id=station.id,
        host_id=station.host_id,
        host_name=host_user_name,
        host_verified=bool(not station.is_demo_sample and station.host and station.host.is_verified_badge),
        name=station.name,
        property_type=station.property_type,
        charger_category=station.charger_category,
        current_type=station.current_type,
        power_rating_kw=station.power_rating_kw,
        electricity_cost_per_kwh=station.electricity_cost_per_kwh if is_owner_or_admin else None,
        price_per_kwh=station.price_per_kwh,
        address=out_address,
        address_masked=masked,
        approx_area=station.approx_area,
        city=station.city,
        state=station.state,
        latitude=out_lat,
        longitude=out_lon,
        distance_km=dist,
        available_days=station.available_days,
        open_time=station.open_time,
        close_time=station.close_time,
        max_booking_minutes=station.max_booking_minutes,
        parking_info=station.parking_info,
        has_solar=station.has_solar,
        solar_capacity_kw=station.solar_capacity_kw,
        supported_vehicles=station.supported_vehicles,
        amenities=station.amenities,
        image_url=station.image_url,
        availability_status=station.availability_status,
        is_active=station.is_active,
        is_demo_sample=station.is_demo_sample,
        average_rating=station.average_rating,
        review_count=station.review_count,
        is_favorite=(station.id in favorite_ids) if favorite_ids else False,
        connectors=[ConnectorResponse.model_validate(c, from_attributes=True) for c in station.connectors],
        availability_rules=[
            AvailabilityRuleResponse.model_validate(r, from_attributes=True)
            for r in station.availability_rules
        ],
        created_at=station.created_at,
    )


def discover_stations(
    db: Session,
    viewer: Optional[User] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: Optional[float] = None,
    city: Optional[str] = None,
    query: Optional[str] = None,
    max_price: Optional[Decimal] = None,
    min_power: Optional[Decimal] = None,
    current_type: Optional[str] = None,
    connector_type: Optional[str] = None,
    vehicle_category: Optional[str] = None,
    availability_status: Optional[str] = None,
    min_rating: Optional[Decimal] = None,
    verified_only: bool = False,
    solar_only: bool = False,
    sort_by: str = "nearest",
) -> List[StationResponse]:
    ref_lat = lat if lat is not None else DAVANAGERE_LAT
    ref_lon = lon if lon is not None else DAVANAGERE_LON

    q = (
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
            Host.verification_status == "approved",
            Host.user.has(
                User.is_active.is_(True) & User.is_suspended.is_(False) & User.is_deleted.is_(False)
            ),
        )
    )

    if city:
        q = q.filter(ChargingStation.city.ilike(f"%{city.strip()}%"))
    if query:
        term = f"%{query.strip()}%"
        q = q.filter(
            (ChargingStation.name.ilike(term))
            | (ChargingStation.city.ilike(term))
            | (ChargingStation.approx_area.ilike(term))
        )
    if max_price is not None:
        q = q.filter(ChargingStation.price_per_kwh <= max_price)
    if min_power is not None:
        q = q.filter(ChargingStation.power_rating_kw >= min_power)
    if current_type:
        q = q.filter(ChargingStation.current_type == current_type.upper())
    if availability_status:
        q = q.filter(ChargingStation.availability_status == availability_status)
    if min_rating is not None:
        q = q.filter(ChargingStation.average_rating >= min_rating)
    if verified_only:
        q = q.filter(Host.is_verified_badge.is_(True), ChargingStation.is_demo_sample.is_(False))
    if solar_only:
        q = q.filter(ChargingStation.has_solar.is_(True))

    stations = q.all()

    favorite_ids: Set[int] = set()
    unlocked_ids: Set[int] = set()
    if viewer:
        favorite_ids = {
            row[0] for row in db.query(Favorite.station_id).filter(Favorite.user_id == viewer.id).all()
        }
        unlocked_ids = {
            row[0]
            for row in db.query(Booking.station_id)
            .filter(
                Booking.user_id == viewer.id,
                Booking.status.in_(["accepted", "charging", "completed", "paid"]),
            )
            .all()
        }

    results: List[StationResponse] = []
    for s in stations:
        if connector_type:
            conn_match = any(c.connector_type.lower() == connector_type.lower() for c in s.connectors)
            if not conn_match:
                continue
        if vehicle_category:
            supported = [v.strip().lower() for v in s.supported_vehicles.split(",")]
            if vehicle_category.lower() not in supported:
                continue

        dto = serialize_station(
            db,
            s,
            viewer=viewer,
            ref_lat=ref_lat,
            ref_lon=ref_lon,
            favorite_ids=favorite_ids,
            unlocked_station_ids=unlocked_ids,
        )
        if radius_km is not None and dto.distance_km is not None and dto.distance_km > radius_km:
            continue
        results.append(dto)

    if sort_by == "cheapest":
        results.sort(key=lambda x: (x.price_per_kwh, x.distance_km or 9999))
    elif sort_by == "fastest":
        results.sort(key=lambda x: (-x.power_rating_kw, x.distance_km or 9999))
    elif sort_by == "highest_rated":
        results.sort(key=lambda x: (-x.average_rating, -x.review_count))
    else:
        results.sort(key=lambda x: x.distance_km if x.distance_km is not None else 9999)

    return results


def create_station_for_host(db: Session, host: Host, payload: StationCreateRequest) -> ChargingStation:
    if payload.price_per_kwh < payload.electricity_cost_per_kwh:
        raise AppException("Selling price per kWh should not be lower than electricity cost.")

    station = ChargingStation(
        host_id=host.id,
        is_demo_sample=settings.demo_mode,
        name=payload.name,
        property_type=payload.property_type,
        charger_category=payload.charger_category,
        current_type=payload.current_type,
        power_rating_kw=payload.power_rating_kw,
        electricity_cost_per_kwh=payload.electricity_cost_per_kwh,
        price_per_kwh=payload.price_per_kwh,
        address=payload.address,
        approx_area=payload.approx_area,
        city=payload.city,
        state=payload.state,
        latitude=payload.latitude,
        longitude=payload.longitude,
        available_days=payload.available_days,
        open_time=payload.open_time,
        close_time=payload.close_time,
        max_booking_minutes=payload.max_booking_minutes,
        parking_info=payload.parking_info,
        has_solar=payload.has_solar,
        solar_capacity_kw=payload.solar_capacity_kw,
        supported_vehicles=payload.supported_vehicles,
        amenities=payload.amenities,
        image_url=payload.image_url,
        availability_status=payload.availability_status,
        is_active=True,
    )
    db.add(station)
    db.flush()

    for c in payload.connectors:
        db.add(
            ChargerConnector(
                station_id=station.id,
                connector_type=c.connector_type,
                current_type=c.current_type,
                max_power_kw=c.max_power_kw,
                port_count=c.port_count,
                status=c.status,
            )
        )

    for day in range(7):
        db.add(
            ChargerAvailability(
                station_id=station.id,
                day_of_week=day,
                start_time=payload.open_time,
                end_time=payload.close_time,
                is_available=True,
            )
        )

    base = payload.price_per_kwh
    db.add(
        PricingSetting(
            host_id=host.id,
            station_id=station.id,
            base_price_per_kwh=base,
            min_price_per_kwh=max(
                Decimal("4.00"),
                (payload.electricity_cost_per_kwh + Decimal("2.00")).quantize(Decimal("0.01")),
            ),
            max_price_per_kwh=max(
                Decimal("4.00"),
                payload.electricity_cost_per_kwh + Decimal("2.00"),
                (base * Decimal("1.50")).quantize(Decimal("0.01")),
            ),
            desired_profit_margin_pct=Decimal("25.00"),
            peak_multiplier=Decimal("1.20"),
            off_peak_discount_pct=Decimal("15.00"),
            solar_discount_pct=Decimal("10.00") if payload.has_solar else Decimal("0.00"),
            auto_pricing_enabled=False,
        )
    )
    db.commit()
    return (
        db.query(ChargingStation)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.connectors),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(ChargingStation.id == station.id)
        .first()
    )


def update_station_for_host(
    db: Session,
    host: Host,
    station_id: int,
    payload: StationUpdateRequest,
) -> ChargingStation:
    station = (
        db.query(ChargingStation)
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")
    if station.host_id != host.id:
        raise ForbiddenError("You can only modify your own charging stations")

    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    changed = updates.pop("connectors", None)
    if changed:
        existing = {
            c.id: c for c in db.query(ChargerConnector).filter_by(station_id=station.id).with_for_update()
        }
        seen = set()
        for spec in changed:
            cid = spec.pop("id", None)
            if spec["max_power_kw"] > updates.get("power_rating_kw", station.power_rating_kw):
                raise AppException("Connector power exceeds station power.")
            if cid is None:
                db.add(ChargerConnector(station_id=station.id, **spec))
                continue
            if cid not in existing or cid in seen:
                raise AppException("Select a distinct connector on this charger.")
            seen.add(cid)
            connector = existing[cid]
            if any(getattr(connector, k) != v for k, v in spec.items()):
                if (
                    db.query(Booking.id)
                    .filter(
                        Booking.connector_id == cid,
                        Booking.status.in_(["pending", "accepted", "charging"]),
                    )
                    .first()
                ):
                    raise ConflictError("Resolve outstanding bookings before changing connector capacity.")
                for k, v in spec.items():
                    setattr(connector, k, v)
        db.flush()
        db.expire(station, ["connectors"])
    if updates.get("is_active") is False or updates.get("availability_status") in {
        "offline",
        "maintenance",
    }:
        active_booking = (
            db.query(Booking.id)
            .filter(
                Booking.station_id == station.id,
                Booking.status.in_(["accepted", "charging"]),
            )
            .first()
        )
        if active_booking:
            raise ConflictError(
                "Cannot disable or take charger offline while accepted or active charging bookings exist."
            )

    for k, v in updates.items():
        setattr(station, k, v)
    db.commit()
    return (
        db.query(ChargingStation)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.connectors),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(ChargingStation.id == station.id)
        .first()
    )


def delete_station_for_host(db: Session, host: Host, station_id: int) -> None:
    station = (
        db.query(ChargingStation)
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")
    if station.host_id != host.id:
        raise ForbiddenError("You can only delete your own charging stations")

    blocking = (
        db.query(Booking.id)
        .filter(
            Booking.station_id == station.id,
            Booking.status.in_(["pending", "accepted", "charging"]),
        )
        .first()
    )
    if blocking:
        raise ConflictError("Cannot delete charging station with pending, accepted, or active bookings.")

    station.is_deleted = True
    station.is_active = False
    station.deleted_at = datetime.now(timezone.utc)
    db.commit()


def update_station_schedule(
    db: Session,
    host: Host,
    station_id: int,
    rules: List[AvailabilityRuleInput],
) -> List[ChargerAvailability]:
    station = (
        db.query(ChargingStation)
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")
    if station.host_id != host.id:
        raise ForbiddenError("You can only update your own station schedule")

    db.query(ChargerAvailability).filter(ChargerAvailability.station_id == station.id).delete()
    created: List[ChargerAvailability] = []
    for r in rules:
        rule = ChargerAvailability(
            station_id=station.id,
            day_of_week=r.day_of_week,
            start_time=r.start_time,
            end_time=r.end_time,
            is_available=r.is_available,
        )
        db.add(rule)
        created.append(rule)
    db.commit()
    return (
        db.query(ChargerAvailability)
        .filter(ChargerAvailability.station_id == station.id)
        .order_by(ChargerAvailability.day_of_week)
        .all()
    )


def get_public_platform_stats(db: Session) -> PublicPlatformStats:
    total_stations = (
        db.query(func.count(ChargingStation.id))
        .join(Host, ChargingStation.host_id == Host.id)
        .filter(
            ChargingStation.is_deleted.is_(False),
            ChargingStation.is_active.is_(True),
            Host.verification_status == "approved",
            Host.user.has(
                User.is_active.is_(True) & User.is_suspended.is_(False) & User.is_deleted.is_(False)
            ),
        )
        .scalar()
        or 0
    )
    verified_hosts = (
        db.query(func.count(Host.id)).filter(Host.verification_status == "approved").scalar() or 0
    )
    total_users = (
        db.query(func.count(User.id))
        .join(Role, User.role_id == Role.id)
        .filter(Role.name == "ev_user", User.is_deleted.is_(False))
        .scalar()
        or 0
    )
    completed_sessions = (
        db.query(func.count(ChargingSession.id)).filter(ChargingSession.status == "completed").scalar() or 0
    )
    total_energy = (
        db.query(func.coalesce(func.sum(ChargingSession.energy_delivered_kwh), 0))
        .filter(ChargingSession.status == "completed")
        .scalar()
        or 0
    )
    cities_covered = (
        db.query(func.count(func.distinct(ChargingStation.city)))
        .filter(ChargingStation.is_deleted.is_(False), ChargingStation.is_active.is_(True))
        .scalar()
        or 0
    )
    return PublicPlatformStats(
        total_stations=int(total_stations),
        demo_mode=settings.demo_mode,
        verified_hosts=int(verified_hosts),
        total_users=int(total_users),
        completed_sessions=int(completed_sessions),
        total_energy_kwh=round(float(total_energy), 2),
        cities_covered=int(cities_covered),
    )
