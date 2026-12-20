from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class ConnectorInput(BaseModel):
    connector_type: str = Field(min_length=2, max_length=40)
    current_type: str = Field(pattern="^(AC|DC)$")
    max_power_kw: Decimal = Field(gt=0, le=500)
    port_count: int = Field(default=1, ge=1, le=20)
    status: str = Field(default="available", pattern="^(available|busy|offline|maintenance)$")


class ConnectorResponse(BaseModel):
    id: int
    connector_type: str
    current_type: str
    max_power_kw: Decimal
    port_count: int
    status: str


class AvailabilityRuleInput(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    is_available: bool = True


class AvailabilityRuleResponse(AvailabilityRuleInput):
    id: int


class StationCreateRequest(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    property_type: str = Field(pattern="^(home|shop|public|commercial)$")
    charger_category: str = Field(pattern="^(slow_ac|fast_ac|fast_dc|ultra_dc)$")
    current_type: str = Field(pattern="^(AC|DC)$")
    power_rating_kw: Decimal = Field(gt=0, le=500)
    electricity_cost_per_kwh: Decimal = Field(ge=0, le=100)
    price_per_kwh: Decimal = Field(gt=0, le=200)
    address: str = Field(min_length=5, max_length=500)
    approx_area: str = Field(min_length=2, max_length=150)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(default="Karnataka", min_length=2, max_length=100)
    latitude: Decimal = Field(ge=-90, le=90)
    longitude: Decimal = Field(ge=-180, le=180)
    available_days: str = Field(default="Mon,Tue,Wed,Thu,Fri,Sat,Sun", max_length=100)
    open_time: str = Field(default="06:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    close_time: str = Field(default="23:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    max_booking_minutes: int = Field(default=240, ge=30, le=720)
    parking_info: Optional[str] = Field(default=None, max_length=255)
    has_solar: bool = False
    solar_capacity_kw: Decimal = Field(default=Decimal("0"), ge=0, le=500)
    supported_vehicles: str = Field(default="car,scooter,motorcycle,three_wheeler", max_length=255)
    amenities: Optional[str] = Field(default=None, max_length=500)
    image_url: Optional[str] = Field(default=None, max_length=500)
    availability_status: str = Field(
        default="available", pattern="^(available|busy|offline|maintenance)$"
    )
    connectors: List[ConnectorInput] = Field(min_length=1)


class ConnectorChange(ConnectorInput):
    id: Optional[int] = None


class StationUpdateRequest(BaseModel):
    connectors: Optional[List[ConnectorChange]] = Field(default=None, min_length=1, max_length=20)
    name: Optional[str] = Field(default=None, min_length=3, max_length=150)
    property_type: Optional[str] = Field(default=None, pattern="^(home|shop|public|commercial)$")
    charger_category: Optional[str] = Field(default=None, pattern="^(slow_ac|fast_ac|fast_dc|ultra_dc)$")
    current_type: Optional[str] = Field(default=None, pattern="^(AC|DC)$")
    power_rating_kw: Optional[Decimal] = Field(default=None, gt=0, le=500)
    electricity_cost_per_kwh: Optional[Decimal] = Field(default=None, ge=0, le=100)
    price_per_kwh: Optional[Decimal] = Field(default=None, gt=0, le=200)
    address: Optional[str] = Field(default=None, min_length=5, max_length=500)
    approx_area: Optional[str] = Field(default=None, min_length=2, max_length=150)
    city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)
    latitude: Optional[Decimal] = Field(default=None, ge=-90, le=90)
    longitude: Optional[Decimal] = Field(default=None, ge=-180, le=180)
    available_days: Optional[str] = Field(default=None, max_length=100)
    open_time: Optional[str] = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    close_time: Optional[str] = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    max_booking_minutes: Optional[int] = Field(default=None, ge=30, le=720)
    parking_info: Optional[str] = Field(default=None, max_length=255)
    has_solar: Optional[bool] = None
    solar_capacity_kw: Optional[Decimal] = Field(default=None, ge=0, le=500)
    supported_vehicles: Optional[str] = Field(default=None, max_length=255)
    amenities: Optional[str] = Field(default=None, max_length=500)
    image_url: Optional[str] = Field(default=None, max_length=500)
    availability_status: Optional[str] = Field(
        default=None, pattern="^(available|busy|offline|maintenance)$"
    )
    is_active: Optional[bool] = None


class StationResponse(BaseModel):
    id: int
    host_id: int
    host_name: str
    host_verified: bool
    name: str
    property_type: str
    charger_category: str
    current_type: str
    power_rating_kw: Decimal
    electricity_cost_per_kwh: Optional[Decimal] = None
    price_per_kwh: Decimal
    address: str
    address_masked: bool
    approx_area: str
    city: str
    state: str
    latitude: float
    longitude: float
    distance_km: Optional[float] = None
    available_days: str
    open_time: str
    close_time: str
    max_booking_minutes: int
    parking_info: Optional[str]
    has_solar: bool
    solar_capacity_kw: Decimal
    supported_vehicles: str
    amenities: Optional[str]
    image_url: Optional[str]
    availability_status: str
    is_active: bool
    is_demo_sample: bool
    average_rating: Decimal
    review_count: int
    is_favorite: bool = False
    connectors: List[ConnectorResponse] = []
    availability_rules: List[AvailabilityRuleResponse] = []
    created_at: datetime


class PublicPlatformStats(BaseModel):
    total_stations: int
    demo_mode: bool = False
    verified_hosts: int
    total_users: int
    completed_sessions: int
    total_energy_kwh: float
    cities_covered: int
