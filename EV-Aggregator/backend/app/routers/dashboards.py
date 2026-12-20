from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_host, require_roles
from app.database.connection import get_db
from app.ml.demand_model import predict_24h_demand
from app.models.auth import User
from app.models.booking import Booking, ChargingSession
from app.models.community import Notification
from app.models.finance import Payment
from app.models.host import Host
from app.models.station import ChargingStation
from app.models.vehicle import Vehicle
from app.routers.earnings import build_host_earnings_summary
from app.schemas.common import ApiResponse
from app.services.booking_service import serialize_bookings_batch
from app.services.payment_service import serialize_payments_batch
from app.services.pricing_service import compute_smart_price_recommendation, get_or_create_pricing_setting
from app.services.recommendation_service import recommend_stations
from app.services.session_service import get_authorized_session, serialize_session

router = APIRouter(prefix="/dashboards", tags=["Dashboards"])


@router.get("/user", response_model=ApiResponse[dict])
def ev_user_dashboard(
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    vehicles = (
        db.query(Vehicle)
        .filter(Vehicle.user_id == current_user.id, Vehicle.is_deleted.is_(False))
        .order_by(Vehicle.is_primary.desc())
        .all()
    )
    primary_vehicle = vehicles[0] if vehicles else None
    remaining_range = (
        round(float(primary_vehicle.estimated_range_km) * (float(primary_vehicle.current_battery_pct) / 100.0), 1)
        if primary_vehicle
        else 0.0
    )

    all_user_bookings = (
        db.query(Booking)
        .options(joinedload(Booking.session), joinedload(Booking.payment))
        .filter(Booking.user_id == current_user.id)
        .order_by(Booking.start_time.asc())
        .all()
    )
    unlocked_ids = {
        b.station_id
        for b in all_user_bookings
        if b.status in {"accepted", "charging", "completed", "paid"}
    }
    upcoming = [b for b in all_user_bookings if b.status in {"pending", "accepted"}][:5]
    bookings_by_id = {b.id: b for b in all_user_bookings}

    station_cache: dict[int, ChargingStation] = {}
    recs = recommend_stations(
        db,
        current_user,
        preloaded_vehicles=vehicles,
        preloaded_unlocked_ids=unlocked_ids,
        collect_station_map=station_cache,
    )
    rec_items = recs.get("recommendations", [])
    nearby = [item["station"] for item in rec_items[:4]]

    hosts_cache = {s.host.id: s.host for s in station_cache.values() if s.host}
    connectors_cache = {c.id: c for s in station_cache.values() for c in s.connectors}
    vehicles_cache = {v.id: v for v in vehicles}
    users_cache = {current_user.id: current_user}

    user_sessions = (
        db.query(ChargingSession)
        .filter(ChargingSession.user_id == current_user.id, ChargingSession.status.in_(["active", "completed"]))
        .all()
    )
    active_sess = next((s for s in user_sessions if s.status == "active"), None)
    completed_sessions = [s for s in user_sessions if s.status == "completed"]
    total_energy = round(sum(float(s.billable_energy_kwh) for s in completed_sessions), 2)
    total_carbon = round(sum(float(s.carbon_saved_kg) for s in completed_sessions), 2)

    all_payments = (
        db.query(Payment)
        .filter(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .all()
    )
    lifetime_spent = round(sum(float(p.gross_amount_inr) for p in all_payments if p.status == "completed"), 2)
    recent_payments = all_payments[:5]

    unread_notifications = (
        db.query(func.count(Notification.id))
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .scalar()
        or 0
    )

    return ApiResponse(
        data={
            "primary_vehicle": {
                "id": primary_vehicle.id,
                "label": f"{primary_vehicle.manufacturer} {primary_vehicle.model}",
                "category": primary_vehicle.vehicle_category,
                "battery_capacity_kwh": float(primary_vehicle.battery_capacity_kwh),
                "current_battery_pct": float(primary_vehicle.current_battery_pct),
                "target_battery_pct": float(primary_vehicle.target_battery_pct),
                "estimated_remaining_range_km": remaining_range,
                "supported_connectors": primary_vehicle.supported_connectors,
            }
            if primary_vehicle
            else None,
            "stats": {
                "total_vehicles": len(vehicles),
                "total_sessions": len(completed_sessions),
                "total_energy_kwh": total_energy,
                "total_spent_inr": lifetime_spent,
                "carbon_saved_kg": total_carbon,
                "unread_notifications": int(unread_notifications),
            },
            "active_session": serialize_session(db, get_authorized_session(db, current_user, active_sess.id)).model_dump(mode="json")
            if active_sess
            else None,
            "upcoming_bookings": [
                b.model_dump(mode="json")
                for b in serialize_bookings_batch(
                    db,
                    upcoming,
                    viewer=current_user,
                    preloaded_users=users_cache,
                    preloaded_hosts=hosts_cache,
                    preloaded_stations=station_cache,
                    preloaded_connectors=connectors_cache,
                    preloaded_vehicles=vehicles_cache,
                )
            ],
            "nearby_stations": nearby,
            "recommended_stations": rec_items[:3],
            "recent_transactions": [
                p.model_dump(mode="json")
                for p in serialize_payments_batch(
                    db,
                    recent_payments,
                    preloaded_bookings=bookings_by_id,
                    preloaded_stations=station_cache,
                    preloaded_users=users_cache,
                )
            ],
        }
    )


@router.get("/host", response_model=ApiResponse[dict])
def host_dashboard(
    host: Host = Depends(get_current_host),
    current_user: User = Depends(require_roles("charging_host")),
    db: Session = Depends(get_db),
):
    stations = (
        db.query(ChargingStation)
        .options(joinedload(ChargingStation.pricing_setting))
        .filter(ChargingStation.host_id == host.id, ChargingStation.is_deleted.is_(False))
        .all()
    )
    available_count = sum(1 for s in stations if s.is_active and s.availability_status == "available")
    occupied_count = sum(1 for s in stations if s.availability_status == "busy")

    host_booking_rows = (
        db.query(Booking.status, Booking.station_id)
        .filter(Booking.host_id == host.id)
        .all()
    )
    pending_bookings = sum(1 for st, _ in host_booking_rows if st == "pending")
    accepted_bookings = sum(1 for st, _ in host_booking_rows if st == "accepted")
    station_booking_counts = Counter(sid for _, sid in host_booking_rows)

    active_sessions = (
        db.query(func.count(ChargingSession.id))
        .join(Booking, ChargingSession.booking_id == Booking.id)
        .filter(Booking.host_id == host.id, ChargingSession.status == "active")
        .scalar()
        or 0
    )

    earnings = build_host_earnings_summary(db, host, "monthly", preloaded_stations=stations)
    payments = (
        db.query(Payment)
        .filter(Payment.host_id == host.id)
        .order_by(Payment.created_at.desc())
        .limit(5)
        .all()
    )
    station_map = {s.id: s for s in stations}
    demand_preview = predict_24h_demand(db, city=host.city, charger_type="AC", price_per_kwh=14.0)

    pricing_recs = []
    for s in stations[:3]:
        cnt = station_booking_counts.get(s.id, 0)
        if s.pricing_setting:
            pricing_recs.append(compute_smart_price_recommendation(db, s, s.pricing_setting, recent_bookings_count=cnt))
        else:
            st, setting = get_or_create_pricing_setting(db, host, s.id)
            pricing_recs.append(compute_smart_price_recommendation(db, st, setting, recent_bookings_count=cnt))

    return ApiResponse(
        data={
            "host": {
                "id": host.id,
                "business_name": host.business_name,
                "city": host.city,
                "verification_status": host.verification_status,
                "is_verified_badge": host.is_verified_badge,
                "average_rating": float(host.average_rating),
                "total_reviews": host.total_reviews,
            },
            "stats": {
                "total_chargers": len(stations),
                "available_chargers": available_count,
                "occupied_chargers": occupied_count,
                "pending_booking_requests": pending_bookings,
                "accepted_bookings": accepted_bookings,
                "active_sessions": int(active_sessions),
                "today_earnings_inr": float(earnings.today_earnings_inr),
                "monthly_earnings_inr": float(earnings.monthly_earnings_inr),
                "lifetime_earnings_inr": float(earnings.lifetime_earnings_inr),
                "total_energy_kwh": float(earnings.total_energy_kwh),
                "charger_utilization_pct": float(earnings.charger_utilization_pct),
            },
            "earnings_timeseries": [p.model_dump() for p in earnings.timeseries],
            "recent_transactions": [
                p.model_dump(mode="json")
                for p in serialize_payments_batch(db, payments, preloaded_stations=station_map)
            ],
            "demand_preview": {
                "city": demand_preview["city"],
                "peak_demand_hours": demand_preview["peak_demand_hours"],
                "is_synthetic_dataset": demand_preview["is_synthetic_dataset"],
                "hourly_forecast": demand_preview["hourly_forecast"][::2],
            },
            "smart_pricing_recommendations": pricing_recs,
        }
    )
