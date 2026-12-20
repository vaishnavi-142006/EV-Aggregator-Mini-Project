from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.station import ChargingStation


class Host(Base, TimestampMixin):
    __tablename__ = "hosts"
    __table_args__ = (Index("ix_hosts_verification_status", "verification_status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    business_name: Mapped[Optional[str]] = mapped_column(String(150))
    host_type: Mapped[str] = mapped_column(
        String(40), default="home", nullable=False
    )  # home, shop, commercial, public
    contact_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), default="Karnataka", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="not_submitted", nullable=False
    )  # not_submitted, pending, approved, rejected, suspended
    is_verified_badge: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    average_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), default=Decimal("0.00"), nullable=False
    )
    total_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="host")
    verifications: Mapped[list["HostVerification"]] = relationship(
        back_populates="host", cascade="all, delete-orphan"
    )
    stations: Mapped[list["ChargingStation"]] = relationship(back_populates="host")


class HostVerification(Base, TimestampMixin):
    __tablename__ = "host_verifications"
    __table_args__ = (Index("ix_host_verifications_host_status", "host_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    host_id: Mapped[int] = mapped_column(ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False)
    applicant_name: Mapped[str] = mapped_column(String(120), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    property_type: Mapped[str] = mapped_column(String(50), nullable=False)
    facility_description: Mapped[str] = mapped_column(Text, nullable=False)
    parking_details: Mapped[str] = mapped_column(String(255), nullable=False)
    ownership_declaration: Mapped[str] = mapped_column(String(255), nullable=False)
    safety_earthing_ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    safety_mcb_ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    safety_weatherproof_ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    safety_fire_extinguisher_ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo_verification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending, approved, rejected, suspended
    admin_remarks: Mapped[Optional[str]] = mapped_column(Text)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    host: Mapped["Host"] = relationship(back_populates="verifications")
    documents: Mapped[list["VerificationDocument"]] = relationship(
        back_populates="verification", cascade="all, delete-orphan"
    )


class VerificationDocument(Base, TimestampMixin):
    __tablename__ = "verification_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    verification_id: Mapped[int] = mapped_column(
        ForeignKey("host_verifications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # charger_photo, identity_demo_doc, safety_doc, ownership_demo_doc
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_demo_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    verification: Mapped["HostVerification"] = relationship(back_populates="documents")
