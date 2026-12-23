"""
Suppression checks. STOP is durable and blocks all outreach.
"""
from __future__ import annotations
import hashlib
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import OptOut

logger = logging.getLogger(__name__)


def phone_hash(phone: str) -> str:
    """HMAC-lite: stable hash of the normalized phone number."""
    normalized = phone.strip().replace(" ", "").replace("-", "").lstrip("+")
    return hashlib.sha256(normalized.encode()).hexdigest()


async def is_suppressed(db: AsyncSession, tenant_id: str, phone: str) -> bool:
    h = phone_hash(phone)
    result = await db.execute(
        select(OptOut).where(
            OptOut.tenant_id == tenant_id,
            OptOut.phone_hash == h,
        )
    )
    return result.scalar_one_or_none() is not None


async def suppress_customer(
    db: AsyncSession,
    tenant_id: str,
    phone: str,
    awb: str | None = None,
) -> OptOut:
    """Idempotent. Creates suppression record if not already present."""
    h = phone_hash(phone)
    result = await db.execute(
        select(OptOut).where(
            OptOut.tenant_id == tenant_id,
            OptOut.phone_hash == h,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing
    opt = OptOut(tenant_id=tenant_id, phone_hash=h, awb=awb)
    db.add(opt)
    await db.commit()
    logger.info("Suppressed customer ph_hash=%s tenant=%s", h[:8], tenant_id)
    return opt
