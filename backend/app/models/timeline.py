from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class TimelineEvent(Base):
    """Append-only audit log. Redact all PII before inserting."""
    __tablename__ = "timeline_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    ndr_event_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("ndr_events.id"), index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("conversations.id"), index=True)
    actor: Mapped[str] = mapped_column(String(32))  # system | bot | customer | agent | tms
    event_type: Mapped[str] = mapped_column(String(64))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    # Redacted details only
    details_json: Mapped[dict | None] = mapped_column(JSON)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
