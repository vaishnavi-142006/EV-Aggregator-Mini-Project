from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.models.host import Host
from app.models.station import ChargingStation
from app.schemas.booking import (
    CalculatorEstimateRequest,
    CalculatorEstimateResponse,
    ChargerComparisonItem,
)


def compute_charging_metrics(
    battery_capacity_kwh: Decimal,
    current_pct: Decimal,
    target_pct: Decimal,
    vehicle_max_power_kw: Decimal,
    charger_power_kw: Decimal,
    price_per_kwh: Decimal,
    consumption_kwh_per_km: Decimal = Decimal("0.15"),
    efficiency: Optional[Decimal] = None,
) -> dict:
    if target_pct <= current_pct:
        raise AppException("Target battery percentage must be greater than current battery percentage.")

    eff = efficiency or Decimal(str(settings.DEFAULT_CHARGING_EFFICIENCY))
    required_energy = (
        battery_capacity_kwh * (target_pct - current_pct) / Decimal("100")
    ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    effective_power = min(charger_power_kw, vehicle_max_power_kw).quantize(Decimal("0.01"))
    if effective_power <= 0:
        raise AppException("Effective charging power must be positive.")

    billable_energy = (required_energy / eff).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    estimated_hours = (billable_energy / effective_power).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    estimated_minutes = max(15, int((billable_energy / effective_power) * Decimal("60")))
    recommended_minutes = int(((estimated_minutes + 14) // 15) * 15)

    estimated_cost = (billable_energy * price_per_kwh).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    off_peak_cost = (estimated_cost * Decimal("0.85")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    savings = (estimated_cost - off_peak_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    range_added = (required_energy / consumption_kwh_per_km).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    return {
        "required_energy_kwh": required_energy,
        "billable_energy_kwh": billable_energy,
        "effective_power_kw": effective_power,
        "charging_efficiency": eff,
        "estimated_hours": estimated_hours,
        "estimated_minutes": estimated_minutes,
        "recommended_duration_minutes": recommended_minutes,
        "estimated_cost_inr": estimated_cost,
        "off_peak_estimated_cost_inr": off_peak_cost,
        "potential_off_peak_savings_inr": savings,
        "estimated_range_added_km": range_added,
    }


def estimate_with_comparisons(db: Session, payload: CalculatorEstimateRequest) -> CalculatorEstimateResponse:
    metrics = compute_charging_metrics(
        battery_capacity_kwh=payload.battery_capacity_kwh,
        current_pct=payload.current_battery_pct,
        target_pct=payload.target_battery_pct,
        vehicle_max_power_kw=payload.vehicle_max_power_kw,
        charger_power_kw=payload.charger_power_kw,
        price_per_kwh=payload.price_per_kwh,
        consumption_kwh_per_km=payload.energy_consumption_kwh_per_km or Decimal("0.15"),
        efficiency=payload.efficiency,
    )

    stations = (
        db.query(ChargingStation)
        .join(Host, ChargingStation.host_id == Host.id)
        .filter(
            ChargingStation.is_deleted.is_(False),
            ChargingStation.is_active.is_(True),
            Host.verification_status == "approved",
        )
        .order_by(ChargingStation.price_per_kwh.asc())
        .limit(6)
        .all()
    )
    comparisons: List[ChargerComparisonItem] = []
    for s in stations:
        m = compute_charging_metrics(
            battery_capacity_kwh=payload.battery_capacity_kwh,
            current_pct=payload.current_battery_pct,
            target_pct=payload.target_battery_pct,
            vehicle_max_power_kw=payload.vehicle_max_power_kw,
            charger_power_kw=s.power_rating_kw,
            price_per_kwh=s.price_per_kwh,
            consumption_kwh_per_km=payload.energy_consumption_kwh_per_km or Decimal("0.15"),
            efficiency=payload.efficiency,
        )
        comparisons.append(
            ChargerComparisonItem(
                station_id=s.id,
                station_name=s.name,
                city=s.city,
                power_rating_kw=s.power_rating_kw,
                price_per_kwh=s.price_per_kwh,
                estimated_minutes=m["estimated_minutes"],
                estimated_cost_inr=m["estimated_cost_inr"],
                has_solar=s.has_solar,
            )
        )

    return CalculatorEstimateResponse(**metrics, comparisons=comparisons)
