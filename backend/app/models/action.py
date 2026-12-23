from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, ForeignKey, DateTime, Text, JSON, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class ProposedAction(Base):
    """One confirmed proposal per revision. Invalidated on change."""
    __tablename__ = "proposed_actions"
    __table_args__ = (
        UniqueConstraint("conversation_id", "revision", name="uq_conv_revision"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id"), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    awb: Mapped[str] = mapped_column(String(64), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    action_type: Mapped[str] = mapped_column(String(32))  # reattempt | address | prepaid | rto | opt_out
    # Immutable payload (redacted before storage where needed)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True, default=_uuid)
    confirmation_message_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("messages.id"))
    # Status: pending | confirmed | dispatched | verified | failed | cancelled
    status: Mapped[str] = mapped_column(String(32), default="pending")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TmsAction(Base):
    """One external TMS request per proposed action. Immutable after dispatch."""
    __tablename__ = "tms_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    proposed_action_id: Mapped[str] = mapped_column(String(36), ForeignKey("proposed_actions.id"), nullable=False, unique=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    awb: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(32))
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)  # same as proposed_action
    # Attempts counter
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_attempted_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Result: unknown | verified | failed | conflict
    result: Mapped[str] = mapped_column(String(32), default="unknown")
    response_json: Mapped[dict | None] = mapped_column(JSON)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
