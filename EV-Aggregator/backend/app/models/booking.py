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
    from app.models.finance import Payment


class Booking(Base, TimestampMixin):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_user_status", "user_id", "status"),
        Index("ix_bookings_station_time", "station_id", "start_time", "end_time"),
        Index("ix_bookings_host_status", "host_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    host_id: Mapped[int] = mapped_column(ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False
    )
    connector_id: Mapped[int] = mapped_column(
        ForeignKey("charger_connectors.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)

    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)

    initial_battery_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    target_battery_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    estimated_energy_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    agreed_price_per_kwh: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False
    )  # Frozen at booking creation
    estimated_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False
    )  # pending, accepted, rejected, cancelled, expired, charging, completed, paid, refunded
    host_remarks: Mapped[Optional[str]] = mapped_column(Text)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    reserved_slot: Mapped[Optional["ReservedSlot"]] = relationship(
        back_populates="booking", uselist=False, cascade="all, delete-orphan"
    )
    session: Mapped[Optional["ChargingSession"]] = relationship(back_populates="booking", uselist=False)
    payment: Mapped[Optional["Payment"]] = relationship(back_populates="booking", uselist=False)


class ReservedSlot(Base, TimestampMixin):
    __tablename__ = "reserved_slots"
    __table_args__ = (
        Index(
            "ix_reserved_slots_connector_window", "connector_id", "start_time", "end_time", "is_active"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connector_id: Mapped[int] = mapped_column(
        ForeignKey("charger_connectors.id", ondelete="CASCADE"), nullable=False
    )
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="reserved_slot")


class ChargingSession(Base, TimestampMixin):
    __tablename__ = "charging_sessions"
    __table_args__ = (
        Index("ix_sessions_user_status", "user_id", "status"),
        Index("ix_sessions_station_status", "station_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)

    status: Mapped[str] = mapped_column(
        String(24), default="active", nullable=False
    )  # active, completed, aborted
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    hardware_source: Mapped[str] = mapped_column(
        String(40), default="simulator", nullable=False
    )  # simulator, ocpp_stub

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    simulated_extra_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    initial_battery_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    current_battery_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    target_battery_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)

    effective_power_kw: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    charging_efficiency: Mapped[Decimal] = mapped_column(
        Numeric(4, 3), default=Decimal("0.900"), nullable=False
    )
    energy_delivered_kwh: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), default=Decimal("0.000"), nullable=False
    )
    billable_energy_kwh: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), default=Decimal("0.000"), nullable=False
    )
    rate_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    total_cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    carbon_saved_kg: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), default=Decimal("0.000"), nullable=False
    )

    booking: Mapped["Booking"] = relationship(back_populates="session")
