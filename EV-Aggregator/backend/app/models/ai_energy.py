from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Conversation(Base, TimestampMixin):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_context: Mapped[str] = mapped_column(String(32), nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    title: Mapped[str] = mapped_column(String(160), default="EV Assistant Chat", nullable=False)
    is_cleared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    messages: Mapped[list["ChatMessage"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class ChatMessage(Base, TimestampMixin):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_conv_created", "conversation_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    sender: Mapped[str] = mapped_column(String(16), nullable=False)  # user, assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[Optional[str]] = mapped_column(Text)
    mode_used: Mapped[str] = mapped_column(String(32), default="local_rag", nullable=False)  # llm_rag, local_rag, fallback

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class KnowledgeDocument(Base, TimestampMixin):
    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    indexed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class DemandPrediction(Base, TimestampMixin):
    __tablename__ = "demand_predictions"
    __table_args__ = (
        Index("ix_demand_predictions_station_hour", "station_id", "target_hour"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[Optional[int]] = mapped_column(ForeignKey("charging_stations.id", ondelete="SET NULL"))
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    target_hour: Mapped[int] = mapped_column(Integer, nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_sessions: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    predicted_energy_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    predicted_utilization_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    is_synthetic_model: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)


class EnergyRecord(Base, TimestampMixin):
    __tablename__ = "energy_records"
    __table_args__ = (
        Index("ix_energy_records_user_recorded", "user_id", "recorded_at"),
        Index("ix_energy_records_station_recorded", "station_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    host_id: Mapped[Optional[int]] = mapped_column(ForeignKey("hosts.id", ondelete="SET NULL"))
    station_id: Mapped[Optional[int]] = mapped_column(ForeignKey("charging_stations.id", ondelete="SET NULL"))
    session_id: Mapped[Optional[int]] = mapped_column(ForeignKey("charging_sessions.id", ondelete="SET NULL"))
    energy_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    solar_energy_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    grid_energy_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    carbon_saved_kg: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    is_peak_hour: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
