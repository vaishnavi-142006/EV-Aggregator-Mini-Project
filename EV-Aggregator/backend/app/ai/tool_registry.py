from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.booking import Booking, ChargingSession
from app.models.finance import HostEarning, Payment
from app.models.host import Host
from app.models.station import ChargingStation
from app.models.vehicle import Vehicle
from app.services.recommendation_service import recommend_stations
from app.services.station_service import discover_stations


def get_authorized_live_context(
    db: Session, user: User, message: str, lat=None, lon=None
) -> Dict[str, Any]:
    """
    Retrieve strictly role-authorized, account-scoped live database information.
    The LLM never executes raw SQL or accesses another user's private records.
    """
    role = user.role.name if user.role else "ev_user"
    q = message.lower()
    ctx: Dict[str, Any] = {"role": role}

    if role == "ev_user":
        vehicles = (
            db.query(Vehicle).filter(Vehicle.user_id == user.id, Vehicle.is_deleted.is_(False)).all()
        )
        ctx["vehicles"] = [
            {
                "name": f"{v.manufacturer} {v.model}",
                "battery_pct": float(v.current_battery_pct),
                "target_pct": float(v.target_battery_pct),
                "capacity_kwh": float(v.battery_capacity_kwh),
                "connectors": v.supported_connectors,
            }
            for v in vehicles
        ]

        if any(k in q for k in ["book", "slot", "status", "reservation", "history", "cancel"]):
            bookings = (
                db.query(Booking)
                .filter(Booking.user_id == user.id)
                .order_by(Booking.created_at.desc())
                .limit(5)
                .all()
            )
            ctx["recent_bookings"] = [
                {
                    "reference": b.booking_reference,
                    "status": b.status,
                    "estimated_cost_inr": float(b.estimated_cost_inr),
                    "start_time": b.start_time.isoformat(),
                }
                for b in bookings
            ]

        if any(k in q for k in ["pay", "invoice", "receipt", "spent", "transaction"]):
            payments = (
                db.query(Payment)
                .filter(Payment.user_id == user.id)
                .order_by(Payment.created_at.desc())
                .limit(5)
                .all()
            )
            ctx["recent_payments"] = [
                {
                    "transaction_id": p.transaction_id,
                    "amount_inr": float(p.gross_amount_inr),
                    "status": p.status,
                    "invoice": p.invoice_number,
                }
                for p in payments
            ]

        if any(
            k in q
            for k in ["near", "charger", "station", "recommend", "cheap", "low battery", "find", "solar"]
        ):
            recs = recommend_stations(
                db, user, lat=lat, lon=lon, prefer_solar=("solar" in q or "eco" in q)
            )
            top = recs.get("recommendations", [])[:3]
            ctx["recommended_stations"] = [
                {
                    "name": item["station"]["name"],
                    "city": item["station"]["city"],
                    "price_per_kwh": float(item["station"]["price_per_kwh"]),
                    "power_kw": float(item["station"]["power_rating_kw"]),
                    "distance_km": item["station"]["distance_km"],
                    "has_solar": item["station"]["has_solar"],
                    "score": item["score"],
                }
                for item in top
            ]

    elif role == "charging_host":
        host = db.query(Host).filter(Host.user_id == user.id).first()
        if host:
            ctx["verification_status"] = host.verification_status
            stations = (
                db.query(ChargingStation)
                .filter(ChargingStation.host_id == host.id, ChargingStation.is_deleted.is_(False))
                .all()
            )
            ctx["stations"] = [
                {
                    "name": s.name,
                    "city": s.city,
                    "price_per_kwh": float(s.price_per_kwh),
                    "availability": s.availability_status,
                    "has_solar": s.has_solar,
                }
                for s in stations
            ]
            if any(k in q for k in ["earn", "revenue", "profit", "income", "payout"]):
                earnings = (
                    db.query(HostEarning)
                    .filter(HostEarning.host_id == host.id, HostEarning.is_reversed.is_(False))
                    .all()
                )
                ctx["earnings_summary"] = {
                    "total_net_profit_inr": round(sum(float(e.net_profit_inr) for e in earnings), 2),
                    "total_energy_kwh": round(sum(float(e.energy_supplied_kwh) for e in earnings), 2),
                    "transactions_count": len(earnings),
                }
            if any(k in q for k in ["book", "request", "pending"]):
                pending_count = (
                    db.query(Booking)
                    .filter(Booking.host_id == host.id, Booking.status == "pending")
                    .count()
                )
                ctx["pending_bookings_count"] = pending_count

    elif role == "admin":
        ctx["platform_counts"] = {
            "total_stations": db.query(ChargingStation)
            .filter(ChargingStation.is_deleted.is_(False))
            .count(),
            "total_bookings": db.query(Booking).count(),
            "active_sessions": db.query(ChargingSession)
            .filter(ChargingSession.status == "active")
            .count(),
        }

    return ctx
