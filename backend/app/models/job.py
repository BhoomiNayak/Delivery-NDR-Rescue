from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, JSON, Integer, UniqueConstraint, Float
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class ScheduledJob(Base):
    """Durable, at-most-once job queue."""
    __tablename__ = "scheduled_jobs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "purpose", "episode_id", name="uq_job_purpose_episode"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    # Purpose: reminder | handoff | tms_write | opt_out_sync | reconcile
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    # Episode binds the job to a conversation turn or action
    episode_id: Mapped[str] = mapped_column(String(64), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    # Status: pending | running | done | cancelled | failed
    status: Mapped[str] = mapped_column(String(16), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime)
    payload_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


class RateReservation(Base):
    """Per-credential request timestamps for rolling-window rate limiting."""
    __tablename__ = "rate_reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    # Fingerprint of the credential (never the key itself)
    credential_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reserved_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
