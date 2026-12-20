from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_host, get_current_user
from app.database.connection import get_db
from app.models.ai_energy import EnergyRecord
from app.models.auth import User
from app.models.host import Host
from app.models.station import ChargingStation
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/energy", tags=["Smart Energy Management"])


def _summarize_energy(records: list[EnergyRecord], period: str) -> dict:
    total_kwh = sum(float(r.energy_kwh) for r in records)
    solar_kwh = sum(float(r.solar_energy_kwh) for r in records)
    grid_kwh = sum(float(r.grid_energy_kwh) for r in records)
    total_cost = sum(float(r.estimated_cost_inr) for r in records)
    carbon_saved = sum(float(r.carbon_saved_kg) for r in records)
    peak_kwh = sum(float(r.energy_kwh) for r in records if r.is_peak_hour)
    off_peak_kwh = total_kwh - peak_kwh

    buckets = defaultdict(
        lambda: {"solar_kwh": 0.0, "grid_kwh": 0.0, "total_kwh": 0.0, "carbon_saved_kg": 0.0}
    )
    for r in records:
        from app.services.timing import IST

        ts = r.recorded_at
        ts = (ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)).astimezone(IST)
        if period == "daily":
            key = ts.strftime("%Y-%m-%d")
        elif period == "weekly":
            key = f"{ts.isocalendar().year}-W{ts.isocalendar().week:02d}"
        else:
            key = ts.strftime("%Y-%m")
        buckets[key]["solar_kwh"] += float(r.solar_energy_kwh)
        buckets[key]["grid_kwh"] += float(r.grid_energy_kwh)
        buckets[key]["total_kwh"] += float(r.energy_kwh)
        buckets[key]["carbon_saved_kg"] += float(r.carbon_saved_kg)

    solar_share = round((solar_kwh / total_kwh) * 100, 1) if total_kwh > 0 else 0.0
    potential_off_peak_savings = round(peak_kwh * 2.5, 2)

    return {
        "summary": {
            "total_energy_kwh": round(total_kwh, 2),
            "solar_energy_kwh": round(solar_kwh, 2),
            "grid_energy_kwh": round(grid_kwh, 2),
            "solar_share_pct": solar_share,
            "total_cost_inr": round(total_cost, 2),
            "carbon_saved_kg": round(carbon_saved, 2),
            "peak_energy_kwh": round(peak_kwh, 2),
            "off_peak_energy_kwh": round(off_peak_kwh, 2),
            "estimated_off_peak_shift_savings_inr": potential_off_peak_savings,
        },
        "timeseries": [
            {"label": k, **{m: round(val, 2) for m, val in v.items()}} for k, v in sorted(buckets.items())
        ],
        "methodology": {
            "note": "Values reflect simulated/recorded charging sessions alongside configurable emission factors.",
            "grid_co2_kg_per_kwh": settings.GRID_CO2_KG_PER_KWH,
            "solar_co2_kg_per_kwh": settings.SOLAR_CO2_KG_PER_KWH,
            "petrol_co2_kg_per_km": settings.PETROL_CO2_KG_PER_KM,
            "assumed_savings_inr_per_kwh": 2.5,
            "peak_hours_ist": "08:00-10:59, 18:00-21:59",
            "smart_scheduling_tip": "Charging during off-peak (13:00-16:00 solar window or 00:00-05:00 night) lowers grid strain and cost.",
        },
    }


@router.get("/user", response_model=ApiResponse[dict])
def user_energy_analytics(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    records = (
        db.query(EnergyRecord)
        .filter(EnergyRecord.user_id == current_user.id)
        .order_by(EnergyRecord.recorded_at.asc())
        .all()
    )
    return ApiResponse(data=_summarize_energy(records, period))


@router.get("/host", response_model=ApiResponse[dict])
def host_energy_analytics(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    records = (
        db.query(EnergyRecord)
        .filter(EnergyRecord.host_id == host.id)
        .order_by(EnergyRecord.recorded_at.asc())
        .all()
    )
    solar_stations = (
        db.query(ChargingStation)
        .filter(ChargingStation.host_id == host.id, ChargingStation.is_deleted.is_(False))
        .all()
    )
    data = _summarize_energy(records, period)
    data["solar_stations"] = [
        {
            "id": s.id,
            "name": s.name,
            "has_solar": s.has_solar,
            "solar_capacity_kw": float(s.solar_capacity_kw),
            "price_per_kwh": float(s.price_per_kwh),
        }
        for s in solar_stations
    ]
    return ApiResponse(data=data)
