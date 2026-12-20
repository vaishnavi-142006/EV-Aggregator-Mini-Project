from datetime import datetime, timezone, timedelta
from app.services.timing import IST
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.booking import Booking
from app.models.finance import PricingHistory, PricingSetting
from app.models.host import Host
from app.models.station import ChargingStation


class PricingSettingUpdateRequest(BaseModel):
    base_price_per_kwh: Optional[Decimal] = Field(default=None, gt=0, le=200)
    min_price_per_kwh: Optional[Decimal] = Field(default=None, gt=0, le=200)
    max_price_per_kwh: Optional[Decimal] = Field(default=None, gt=0, le=300)
    desired_profit_margin_pct: Optional[Decimal] = Field(default=None, ge=0, le=200)
    peak_multiplier: Optional[Decimal] = Field(default=None, ge=1, le=3)
    off_peak_discount_pct: Optional[Decimal] = Field(default=None, ge=0, le=50)
    solar_discount_pct: Optional[Decimal] = Field(default=None, ge=0, le=50)
    auto_pricing_enabled: Optional[bool] = None


def get_or_create_pricing_setting(
    db: Session, host: Host, station_id: int
) -> tuple[ChargingStation, PricingSetting]:
    station = (
        db.query(ChargingStation)
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")
    if station.host_id != host.id:
        raise ForbiddenError("You can only manage pricing for your own stations")

    setting = db.query(PricingSetting).filter(PricingSetting.station_id == station.id).first()
    if not setting:
        setting = PricingSetting(
            host_id=host.id,
            station_id=station.id,
            base_price_per_kwh=station.price_per_kwh,
            min_price_per_kwh=max(Decimal("4.00"), station.electricity_cost_per_kwh + Decimal("2.00")),
            max_price_per_kwh=max(
                Decimal("4.00"),
                station.electricity_cost_per_kwh + Decimal("2.00"),
                (station.price_per_kwh * Decimal("1.50")).quantize(Decimal("0.01")),
            ),
            desired_profit_margin_pct=Decimal("25.00"),
            peak_multiplier=Decimal("1.20"),
            off_peak_discount_pct=Decimal("15.00"),
            solar_discount_pct=Decimal("10.00") if station.has_solar else Decimal("0.00"),
            auto_pricing_enabled=False,
        )
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return station, setting


def compute_smart_price_recommendation(
    db: Session,
    station: ChargingStation,
    setting: PricingSetting,
    recent_bookings_count: Optional[int] = None,
) -> dict:
    now = datetime.now(IST)
    hour = now.hour
    is_weekend = now.weekday() >= 5
    is_peak = hour in {8, 9, 10, 18, 19, 20, 21}
    is_off_peak = hour in {0, 1, 2, 3, 4, 5, 13, 14, 15}

    recent_bookings = (
        recent_bookings_count
        if recent_bookings_count is not None
        else db.query(Booking)
        .filter(
            Booking.station_id == station.id,
            Booking.created_at >= now - timedelta(days=7),
            Booking.status.notin_(["expired", "cancelled", "rejected"]),
        )
        .count()
    )
    demand_factor = Decimal("1.08") if recent_bookings >= 5 else Decimal("1.00")
    weekend_factor = Decimal("1.05") if is_weekend else Decimal("1.00")

    elec = station.electricity_cost_per_kwh
    margin_base = elec * (Decimal("1") + (setting.desired_profit_margin_pct / Decimal("100")))
    candidate = max(setting.base_price_per_kwh, margin_base)

    reasons = [
        f"Base electricity cost INR {elec}/kWh + {setting.desired_profit_margin_pct}% target margin = INR {margin_base.quantize(Decimal('0.01'))}/kWh."
    ]

    if is_peak:
        candidate = candidate * setting.peak_multiplier
        reasons.append(f"Peak-hour demand multiplier ({setting.peak_multiplier}x) applied.")
    elif is_off_peak:
        candidate = candidate * (Decimal("1") - (setting.off_peak_discount_pct / Decimal("100")))
        reasons.append(f"Off-peak discount (-{setting.off_peak_discount_pct}%) applied to boost utilization.")

    if station.has_solar and setting.solar_discount_pct > 0 and 9 <= hour <= 16:
        candidate = candidate * (Decimal("1") - (setting.solar_discount_pct / Decimal("100")))
        reasons.append(f"Daytime solar generation discount (-{setting.solar_discount_pct}%) applied.")

    # Distinct from historic demand, emphasize currently occupied ports.
    from sqlalchemy import func
    from app.models.station import ChargerConnector

    live = db.query(Booking).filter(Booking.station_id == station.id, Booking.status == "charging").count()
    capacity = (
        db.query(func.sum(ChargerConnector.port_count))
        .filter(ChargerConnector.station_id == station.id, ChargerConnector.status.in_(["available", "busy"]))
        .scalar()
        or 1
    )
    if live / capacity >= 0.75:
        candidate *= Decimal("1.04")
        reasons.append("At least 75% of usable ports are charging (+4%).")
    candidate = candidate * demand_factor * weekend_factor
    if recent_bookings >= 5:
        reasons.append("Local booking history indicates strong demand (+8%).")
    if is_weekend:
        reasons.append("Weekend demand uplift (+5%) factored in.")

    suggested = max(elec, setting.min_price_per_kwh, min(setting.max_price_per_kwh, candidate)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    est_profit_per_kwh = (suggested - elec).quantize(Decimal("0.01"))

    return {
        "station_id": station.id,
        "station_name": station.name,
        "current_price_per_kwh": float(station.price_per_kwh),
        "suggested_price_per_kwh": float(suggested),
        "electricity_cost_per_kwh": float(elec),
        "estimated_margin_per_kwh": float(est_profit_per_kwh),
        "time_window": "peak" if is_peak else ("off_peak" if is_off_peak else "standard"),
        "is_weekend": is_weekend,
        "has_solar": station.has_solar,
        "historical_bookings": recent_bookings,
        "reasons": reasons,
        "note": "Applying this price updates future bookings only; existing confirmed bookings retain their agreed tariff.",
    }


def apply_station_price(
    db: Session,
    host: Host,
    station_id: int,
    new_price: Decimal,
    reason_summary: str,
) -> ChargingStation:
    station, setting = get_or_create_pricing_setting(db, host, station_id)
    old_price = station.price_per_kwh
    if setting.max_price_per_kwh < max(station.electricity_cost_per_kwh, setting.min_price_per_kwh):
        from app.core.exceptions import AppException

        raise AppException("Set the maximum tariff above the minimum and electricity cost first.")
    clamped = max(
        station.electricity_cost_per_kwh, setting.min_price_per_kwh, min(setting.max_price_per_kwh, new_price)
    ).quantize(Decimal("0.01"))

    db.add(
        PricingHistory(
            station_id=station.id,
            old_price_per_kwh=old_price,
            suggested_price_per_kwh=clamped,
            applied_price_per_kwh=clamped,
            reason_summary=reason_summary,
            applied_by="host",
        )
    )
    station.price_per_kwh = clamped
    db.commit()
    db.refresh(station)
    return station
