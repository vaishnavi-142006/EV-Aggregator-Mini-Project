from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.host import Host
    from app.models.finance import PricingSetting


class ChargingStation(Base, TimestampMixin):
    __tablename__ = "charging_stations"
    __table_args__ = (
        Index("ix_stations_city_active", "city", "is_active", "is_deleted"),
        Index("ix_stations_geo", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    host_id: Mapped[int] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    property_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # home, shop, public, commercial
    charger_category: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # slow_ac, fast_ac, fast_dc, ultra_dc
    current_type: Mapped[str] = mapped_column(String(8), nullable=False)  # AC, DC
    power_rating_kw: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    electricity_cost_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    approx_area: Mapped[str] = mapped_column(String(150), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), default="Karnataka", nullable=False)
    latitude: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    available_days: Mapped[str] = mapped_column(
        String(100), default="Mon,Tue,Wed,Thu,Fri,Sat,Sun", nullable=False
    )
    open_time: Mapped[str] = mapped_column(String(10), default="06:00", nullable=False)
    close_time: Mapped[str] = mapped_column(String(10), default="23:00", nullable=False)
    max_booking_minutes: Mapped[int] = mapped_column(Integer, default=240, nullable=False)
    parking_info: Mapped[Optional[str]] = mapped_column(String(255))
    has_solar: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    solar_capacity_kw: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("0.00"), nullable=False
    )
    supported_vehicles: Mapped[str] = mapped_column(
        String(255), default="car,scooter,motorcycle,three_wheeler", nullable=False
    )
    amenities: Mapped[Optional[str]] = mapped_column(
        String(500)
    )  # WiFi,Restroom,Cafe,CCTV,Covered Parking
    image_url: Mapped[Optional[str]] = mapped_column(String(500))
    availability_status: Mapped[str] = mapped_column(
        String(24), default="available", nullable=False
    )  # available, busy, offline, maintenance
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    average_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), default=Decimal("0.00"), nullable=False
    )
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    host: Mapped["Host"] = relationship(back_populates="stations")
    connectors: Mapped[list["ChargerConnector"]] = relationship(
        back_populates="station", cascade="all, delete-orphan"
    )
    availability_rules: Mapped[list["ChargerAvailability"]] = relationship(
        back_populates="station", cascade="all, delete-orphan"
    )
    pricing_setting: Mapped[Optional["PricingSetting"]] = relationship(
        back_populates="station", uselist=False, cascade="all, delete-orphan"
    )


class ChargerConnector(Base, TimestampMixin):
    __tablename__ = "charger_connectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connector_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # Type 2, CCS2, CHAdeMO, Bharat AC-001, Bharat DC-001, 3-Pin 16A
    current_type: Mapped[str] = mapped_column(String(8), nullable=False)
    max_power_kw: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    port_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="available", nullable=False)

    station: Mapped["ChargingStation"] = relationship(back_populates="connectors")


class ChargerAvailability(Base, TimestampMixin):
    __tablename__ = "charger_availability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    station: Mapped["ChargingStation"] = relationship(back_populates="availability_rules")


class Favorite(Base, TimestampMixin):
    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "station_id", name="uq_favorites_user_station"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
