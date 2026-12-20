from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class VehicleCreateRequest(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=80)
    vehicle_category: str = Field(pattern="^(scooter|motorcycle|car|three_wheeler|commercial)$")
    manufacturer: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=100)
    registration_number: Optional[str] = Field(default=None, max_length=32)
    battery_capacity_kwh: Decimal = Field(gt=0, le=500)
    current_battery_pct: Decimal = Field(default=Decimal("40"), ge=0, le=100)
    target_battery_pct: Decimal = Field(default=Decimal("80"), ge=5, le=100)
    max_charging_power_kw: Decimal = Field(gt=0, le=500)
    supported_connectors: str = Field(min_length=2, max_length=255)
    estimated_range_km: Decimal = Field(gt=0, le=2000)
    energy_consumption_kwh_per_km: Decimal = Field(gt=0, le=5)
    is_primary: bool = False


class VehicleUpdateRequest(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=80)
    vehicle_category: Optional[str] = Field(default=None, pattern="^(scooter|motorcycle|car|three_wheeler|commercial)$")
    manufacturer: Optional[str] = Field(default=None, min_length=1, max_length=80)
    model: Optional[str] = Field(default=None, min_length=1, max_length=100)
    registration_number: Optional[str] = Field(default=None, max_length=32)
    battery_capacity_kwh: Optional[Decimal] = Field(default=None, gt=0, le=500)
    current_battery_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    target_battery_pct: Optional[Decimal] = Field(default=None, ge=5, le=100)
    max_charging_power_kw: Optional[Decimal] = Field(default=None, gt=0, le=500)
    supported_connectors: Optional[str] = Field(default=None, min_length=2, max_length=255)
    estimated_range_km: Optional[Decimal] = Field(default=None, gt=0, le=2000)
    energy_consumption_kwh_per_km: Optional[Decimal] = Field(default=None, gt=0, le=5)
    is_primary: Optional[bool] = None


class VehicleResponse(BaseModel):
    id: int
    user_id: int
    nickname: Optional[str]
    vehicle_category: str
    manufacturer: str
    model: str
    registration_number: Optional[str]
    battery_capacity_kwh: Decimal
    current_battery_pct: Decimal
    target_battery_pct: Decimal
    max_charging_power_kw: Decimal
    supported_connectors: str
    estimated_range_km: Decimal
    energy_consumption_kwh_per_km: Decimal
    estimated_remaining_range_km: Decimal
    is_primary: bool
    created_at: datetime
