from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class CalculatorEstimateRequest(BaseModel):
    battery_capacity_kwh: Decimal = Field(gt=0, le=500)
    current_battery_pct: Decimal = Field(ge=0, le=99)
    target_battery_pct: Decimal = Field(gt=1, le=100)
    vehicle_max_power_kw: Decimal = Field(gt=0, le=500)
    charger_power_kw: Decimal = Field(gt=0, le=500)
    price_per_kwh: Decimal = Field(gt=0, le=200)
    energy_consumption_kwh_per_km: Optional[Decimal] = Field(default=Decimal("0.15"), gt=0, le=5)
    efficiency: Optional[Decimal] = Field(default=None, gt=0.5, le=1.0)


class ChargerComparisonItem(BaseModel):
    station_id: int
    station_name: str
    city: str
    power_rating_kw: Decimal
    price_per_kwh: Decimal
    estimated_minutes: int
    estimated_cost_inr: Decimal
    has_solar: bool


class CalculatorEstimateResponse(BaseModel):
    required_energy_kwh: Decimal
    billable_energy_kwh: Decimal
    effective_power_kw: Decimal
    charging_efficiency: Decimal
    estimated_hours: Decimal
    estimated_minutes: int
    recommended_duration_minutes: int
    estimated_cost_inr: Decimal
    off_peak_estimated_cost_inr: Decimal
    potential_off_peak_savings_inr: Decimal
    estimated_range_added_km: Decimal
    comparisons: List[ChargerComparisonItem] = []


class BookingCreateRequest(BaseModel):
    station_id: int
    connector_id: int
    vehicle_id: int
    start_time: datetime
    duration_minutes: int = Field(ge=15, le=720)
    initial_battery_pct: Decimal = Field(ge=0, le=99)
    target_battery_pct: Decimal = Field(gt=1, le=100)


class BookingActionRequest(BaseModel):
    remarks: Optional[str] = Field(default=None, max_length=500)


class BookingResponse(BaseModel):
    id: int
    booking_reference: str
    user_id: int
    user_name: Optional[str] = None
    host_id: int
    host_name: Optional[str] = None
    station_id: int
    station_name: str
    station_city: str
    station_address: str
    connector_id: int
    connector_type: str
    vehicle_id: int
    vehicle_label: str
    start_time: datetime
    end_time: datetime
    duration_minutes: int
    initial_battery_pct: Decimal
    target_battery_pct: Decimal
    estimated_energy_kwh: Decimal
    agreed_price_per_kwh: Decimal
    estimated_cost_inr: Decimal
    final_cost_inr: Optional[Decimal] = None
    status: str
    host_remarks: Optional[str]
    cancellation_reason: Optional[str]
    session_id: Optional[int] = None
    payment_id: Optional[int] = None
    payment_status: Optional[str] = None
    created_at: datetime


class TimeSlotAvailability(BaseModel):
    start_time: datetime
    end_time: datetime
    label: str
    available_ports: int
    total_ports: int
    is_available: bool
