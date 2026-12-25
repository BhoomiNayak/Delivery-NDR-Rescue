"""
Analytics and brand-configuration API.
Brand settings let ops narrow allowed actions but cannot loosen global safety.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from ..database import get_db
from ..models import (
    Conversation, NDREvent, TmsAction, ProposedAction,
    UsageRecord, Brand, Tenant, User,
)
from ..api.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analytics", dependencies=[Depends(get_current_user)])


# ── Metrics ───────────────────────────────────────────────────────────────────

@router.get("/metrics")
async def metrics(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    days: int = 7,
):
    tid = user.tenant_id
    since = datetime.utcnow() - timedelta(days=days)

    # Outreach SLA: contacted within 30 min of attempted_at
    sla_eligible = await db.scalar(
        select(func.count(NDREvent.id)).where(
            NDREvent.tenant_id == tid,
            NDREvent.attempted_at.isnot(None),
            NDREvent.attempted_at >= since,
        )
    ) or 0

    # Verified actions by type
    result = await db.execute(
        select(TmsAction.action_type, func.count(TmsAction.id)).where(
            TmsAction.tenant_id == tid,
            TmsAction.result == "verified",
            TmsAction.verified_at >= since,
        ).group_by(TmsAction.action_type)
    )
    actions_by_type = {row[0]: row[1] for row in result.all()}

    # Model cost estimate
    cost_result = await db.execute(
        select(
            func.sum(UsageRecord.input_cost_usd + UsageRecord.output_cost_usd),
            func.sum(UsageRecord.input_tokens + UsageRecord.output_tokens),
        ).where(
            UsageRecord.tenant_id == tid,
            UsageRecord.recorded_at >= since,
        )
    )
    cost_row = cost_result.one()
    total_cost_usd = float(cost_row[0] or 0)
    total_tokens = int(cost_row[1] or 0)

    total_verified = sum(actions_by_type.values())

    return {
        "period_days": days,
        "sla_eligible_ndrs": sla_eligible,
        "verified_actions_by_type": actions_by_type,
        "total_verified_actions": total_verified,
        "cost_usd_estimate": round(total_cost_usd, 4),
        "total_tokens": total_tokens,
        "cost_per_action_usd": round(total_cost_usd / max(total_verified, 1), 4),
        "note": "Verified rescue % (actual deliveries) requires downstream courier evidence — not yet available.",
    }


# ── Brand configuration ───────────────────────────────────────────────────────

class BrandUpdate(BaseModel):
    tone: Optional[str] = None
    supported_languages: Optional[list[str]] = None
    allowed_actions: Optional[list[str]] = None


GLOBAL_ALLOWED_ACTIONS = {"reattempt", "address", "prepaid", "rto", "opt_out"}
SUPPORTED_LANGUAGES = {"en", "hi", "hinglish", "ta"}


@router.get("/brands")
async def list_brands(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Brand).where(Brand.tenant_id == user.tenant_id)
    )
    brands = result.scalars().all()
    return [_serialize_brand(b) for b in brands]


@router.patch("/brands/{brand_id}")
async def update_brand(
    brand_id: str,
    body: BrandUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Brand).where(Brand.id == brand_id, Brand.tenant_id == user.tenant_id)
    )
    brand = result.scalar_one_or_none()
    if not brand:
        raise HTTPException(status_code=404)

    if body.tone is not None:
        brand.tone = body.tone

    if body.supported_languages is not None:
        invalid = set(body.supported_languages) - SUPPORTED_LANGUAGES
        if invalid:
            raise HTTPException(400, f"Unsupported languages: {invalid}")
        brand.supported_languages = body.supported_languages

    if body.allowed_actions is not None:
        # Brand can only restrict, never expand beyond global set
        invalid = set(body.allowed_actions) - GLOBAL_ALLOWED_ACTIONS
        if invalid:
            raise HTTPException(400, f"Invalid actions: {invalid}")
        brand.allowed_actions = body.allowed_actions

    await db.commit()
    return _serialize_brand(brand)


def _serialize_brand(b: Brand) -> dict:
    return {
        "id": b.id,
        "name": b.name,
        "tone": b.tone,
        "supported_languages": b.supported_languages,
        "allowed_actions": b.allowed_actions,
    }
