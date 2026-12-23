from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, Boolean, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class OptOut(Base):
    """Durable suppression. Never delete. Keyed by phone fingerprint."""
    __tablename__ = "opt_outs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "phone_hash", name="uq_optout_tenant_phone"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    awb: Mapped[str | None] = mapped_column(String(64))  # original AWB that triggered
    suppressed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # TMS sync status
    tms_synced: Mapped[bool] = mapped_column(Boolean, default=False)
    tms_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
