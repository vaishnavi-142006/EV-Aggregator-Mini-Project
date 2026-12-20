from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.auth import User


class Vehicle(Base, TimestampMixin):
    __tablename__ = "vehicles"
    __table_args__ = (Index("ix_vehicles_user_active", "user_id", "is_deleted"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    nickname: Mapped[Optional[str]] = mapped_column(String(80))
    vehicle_category: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # scooter, motorcycle, car, three_wheeler, commercial
    manufacturer: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    registration_number: Mapped[Optional[str]] = mapped_column(String(32))
    battery_capacity_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    current_battery_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("40.00"), nullable=False
    )
    target_battery_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("80.00"), nullable=False
    )
    max_charging_power_kw: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    supported_connectors: Mapped[str] = mapped_column(
        String(255), nullable=False
    )  # comma-separated e.g. "Type 2,CCS2"
    estimated_range_km: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    energy_consumption_kwh_per_km: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="vehicles")
