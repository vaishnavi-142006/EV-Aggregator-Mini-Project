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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.station import ChargingStation


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_user_status", "user_id", "status"),
        Index("ix_payments_host_status", "host_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transaction_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True)
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("charging_sessions.id", ondelete="SET NULL")
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    host_id: Mapped[int] = mapped_column(ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False)

    payment_method: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # upi, debit_card, credit_card, net_banking, wallet, razorpay_test
    gateway_mode: Mapped[str] = mapped_column(
        String(32), default="simulated", nullable=False
    )  # simulated, razorpay_test
    gateway_order_id: Mapped[Optional[str]] = mapped_column(String(100))
    gateway_payment_id: Mapped[Optional[str]] = mapped_column(String(100))

    energy_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    rate_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    gross_amount_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    platform_commission_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    host_net_amount_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)

    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False
    )  # pending, completed, failed, refunded
    failure_reason: Mapped[Optional[str]] = mapped_column(String(255))
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    booking: Mapped["Booking"] = relationship(back_populates="payment")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="payment")


class Refund(Base, TimestampMixin):
    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    refund_reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    processed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    amount_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="completed", nullable=False
    )  # pending, completed, rejected
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    payment: Mapped["Payment"] = relationship(back_populates="refunds")


class HostEarning(Base, TimestampMixin):
    __tablename__ = "host_earnings"
    __table_args__ = (Index("ix_host_earnings_host_created", "host_id", "earned_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    host_id: Mapped[int] = mapped_column(ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False
    )
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("payments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    gross_revenue_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    electricity_expense_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    platform_commission_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    net_profit_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    energy_supplied_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    is_reversed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PricingSetting(Base, TimestampMixin):
    __tablename__ = "pricing_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    host_id: Mapped[int] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    base_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    min_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    max_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    desired_profit_margin_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("25.00"), nullable=False
    )
    peak_multiplier: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), default=Decimal("1.20"), nullable=False
    )
    off_peak_discount_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("15.00"), nullable=False
    )
    solar_discount_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10.00"), nullable=False
    )
    auto_pricing_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    station: Mapped["ChargingStation"] = relationship(back_populates="pricing_setting")


class PricingHistory(Base, TimestampMixin):
    __tablename__ = "pricing_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("charging_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    old_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    suggested_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    applied_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    reason_summary: Mapped[str] = mapped_column(Text, nullable=False)
    applied_by: Mapped[str] = mapped_column(String(32), default="host", nullable=False)
