from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_host
from app.database.connection import get_db
from app.models.finance import PricingHistory
from app.models.host import Host
from app.models.station import ChargingStation
from app.schemas.common import ApiResponse
from app.services.pricing_service import (
    PricingSettingUpdateRequest,
    apply_station_price,
    compute_smart_price_recommendation,
    get_or_create_pricing_setting,
)

router = APIRouter(prefix="/pricing", tags=["Smart Dynamic Pricing"])


class ApplyPriceRequest(BaseModel):
    new_price_per_kwh: Decimal = Field(gt=0, le=300)
    reason: str = Field(default="Applied smart pricing recommendation", max_length=255)


@router.get("/host/overview", response_model=ApiResponse[List[dict]])
def host_pricing_overview(
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    stations = (
        db.query(ChargingStation)
        .filter(ChargingStation.host_id == host.id, ChargingStation.is_deleted.is_(False))
        .all()
    )
    out = []
    for s in stations:
        station, setting = get_or_create_pricing_setting(db, host, s.id)
        rec = compute_smart_price_recommendation(db, station, setting)
        history = (
            db.query(PricingHistory)
            .filter(PricingHistory.station_id == station.id)
            .order_by(PricingHistory.created_at.desc())
            .limit(10)
            .all()
        )
        out.append(
            {
                "setting": {
                    "base_price_per_kwh": float(setting.base_price_per_kwh),
                    "min_price_per_kwh": float(setting.min_price_per_kwh),
                    "max_price_per_kwh": float(setting.max_price_per_kwh),
                    "desired_profit_margin_pct": float(setting.desired_profit_margin_pct),
                    "peak_multiplier": float(setting.peak_multiplier),
                    "off_peak_discount_pct": float(setting.off_peak_discount_pct),
                    "solar_discount_pct": float(setting.solar_discount_pct),
                    "auto_pricing_enabled": setting.auto_pricing_enabled,
                },
                "recommendation": rec,
                "history": [
                    {
                        "id": h.id,
                        "old_price_per_kwh": float(h.old_price_per_kwh),
                        "applied_price_per_kwh": float(h.applied_price_per_kwh),
                        "reason_summary": h.reason_summary,
                        "created_at": h.created_at.isoformat(),
                    }
                    for h in history
                ],
            }
        )
    return ApiResponse(data=out)


@router.patch("/stations/{station_id}/settings", response_model=ApiResponse[dict])
def update_pricing_settings(
    station_id: int,
    payload: PricingSettingUpdateRequest,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    station, setting = get_or_create_pricing_setting(db, host, station_id)
    for k, v in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(setting, k, v)
    if (
        setting.min_price_per_kwh > setting.max_price_per_kwh
        or setting.max_price_per_kwh < station.electricity_cost_per_kwh
    ):
        from app.core.exceptions import AppException

        raise AppException("Maximum tariff must cover electricity cost and the minimum tariff.")
    db.commit()
    db.refresh(setting)
    rec = compute_smart_price_recommendation(db, station, setting)
    return ApiResponse(message="Pricing configuration updated", data={"recommendation": rec})


@router.post("/stations/{station_id}/apply", response_model=ApiResponse[dict])
def apply_price(
    station_id: int,
    payload: ApplyPriceRequest,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    station = apply_station_price(db, host, station_id, payload.new_price_per_kwh, payload.reason)
    return ApiResponse(
        message="Station price updated for future bookings",
        data={"station_id": station.id, "price_per_kwh": float(station.price_per_kwh)},
    )
