from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.branch import JSONType, utc_now
from app.models.enums import WhatsAppProcessingStatus


class WhatsAppLog(Base):
    __tablename__ = "whatsapp_logs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    wamid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    sender_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    wa_user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_message: Mapped[str] = mapped_column(Text, nullable=False)
    triage_result: Mapped[str] = mapped_column(String(50), nullable=False)
    processing_status: Mapped[WhatsAppProcessingStatus] = mapped_column(
        Enum(
            WhatsAppProcessingStatus,
            name="whatsapp_processing_status_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        default=WhatsAppProcessingStatus.PENDING,
        nullable=False,
        index=True,
    )
    parsed_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    linked_order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    needs_human_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    branch_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("branches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
