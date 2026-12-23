from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, ForeignKey, DateTime, Text, JSON, Integer, UniqueConstraint, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (UniqueConstraint("tenant_id", "awb", name="uq_tenant_awb"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    awb: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="NDR")  # NDR | REATTEMPT_SCHEDULED | DELIVERED | RTO etc.
    payment_mode: Mapped[str | None] = mapped_column(String(32))
    cod_amount: Mapped[float | None] = mapped_column(Float)
    # Address stored as JSON (never logged externally)
    address_json: Mapped[dict | None] = mapped_column(JSON)
    next_attempt_json: Mapped[dict | None] = mapped_column(JSON)
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False)
    # Encrypted customer info
    customer_name_enc: Mapped[str | None] = mapped_column(Text)
    customer_phone_enc: Mapped[str | None] = mapped_column(Text)
    customer_phone_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    preferred_language: Mapped[str | None] = mapped_column(String(16))
    # Items as JSON
    items_json: Mapped[list | None] = mapped_column(JSON)
    # Timestamps
    tms_updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    ndr_events: Mapped[list[NDREvent]] = relationship("NDREvent", back_populates="shipment")


class NDREvent(Base):
    __tablename__ = "ndr_events"
    __table_args__ = (UniqueConstraint("tenant_id", "ndr_id", name="uq_tenant_ndr"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    shipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("shipments.id"), nullable=False, index=True)
    ndr_id: Mapped[str] = mapped_column(String(64), nullable=False)
    awb: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64))
    courier_remark: Mapped[str | None] = mapped_column(Text)
    attempt_no: Mapped[int] = mapped_column(Integer, default=1)
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime)
    brand: Mapped[str | None] = mapped_column(String(255))
    # Status of outreach
    outreach_status: Mapped[str] = mapped_column(String(32), default="pending")
    # pending | dispatched | replied | resolved | opted_out | closed | handed_off
    outreach_dispatched_at: Mapped[datetime | None] = mapped_column(DateTime)
    first_reply_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Stale flag
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    shipment: Mapped[Shipment] = relationship("Shipment", back_populates="ndr_events")
