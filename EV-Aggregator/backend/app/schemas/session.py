from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class SessionStartRequest(BaseModel):
    booking_id: int


class SessionFastForwardRequest(BaseModel):
    minutes: int = Field(default=15, ge=1, le=360)


class ChargingSessionResponse(BaseModel):
    id: int
    session_code: str
    booking_id: int
    booking_reference: str
    user_id: int
    station_id: int
    station_name: str
    station_city: str
    vehicle_id: int
    vehicle_label: str
    battery_capacity_kwh: Decimal
    status: str
    is_simulated: bool
    hardware_source: str
    started_at: datetime
    ended_at: Optional[datetime]
    elapsed_seconds: int
    remaining_estimated_seconds: int
    initial_battery_pct: Decimal
    current_battery_pct: Decimal
    target_battery_pct: Decimal
    progress_pct: Decimal
    effective_power_kw: Decimal
    charging_efficiency: Decimal
    energy_delivered_kwh: Decimal
    billable_energy_kwh: Decimal
    rate_per_kwh: Decimal
    total_cost_inr: Decimal
    carbon_saved_kg: Decimal
    has_solar: bool
    payment_status: Optional[str] = None
