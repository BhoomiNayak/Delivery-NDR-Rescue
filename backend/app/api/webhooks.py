"""
Inbound webhook receiver for TMS ndr.created events.
Treats unverified events as hints and re-fetches authoritative data.
Polling continues even when webhooks are enabled.
"""
from __future__ import annotations
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..config import get_settings
from ..workers.ingestion import _upsert_event
from ..integrations.tms.client import tms_request

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/webhooks")


@router.post("/ndr")
async def receive_ndr_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Receives ndr.created events from the TMS.
    We treat the payload as a hint only — re-fetch the NDR for authoritative data.
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    awb = body.get("awb")
    ndr_id = body.get("ndr_id")
    if not awb and not ndr_id:
        raise HTTPException(status_code=400, detail="Missing awb or ndr_id")

    settings = get_settings()
    if not settings.tms_api_key:
        logger.warning("Webhook received but TMS_API_KEY not configured")
        return {"status": "accepted"}

    # Re-fetch authoritative NDR data from TMS
    try:
        resp = await tms_request(
            db, "GET",
            f"/v1/ndr?awb={awb}&status=open",
            settings.tms_api_key,
        )
        events = resp.get("data") or []
    except Exception as exc:
        logger.warning("Webhook re-fetch failed for awb=%s: %s", awb, exc)
        return {"status": "accepted", "note": "re-fetch failed, polling will recover"}

    if not events:
        return {"status": "accepted", "note": "no open NDR found"}

    # Find tenant (use default tenant for now)
    from sqlalchemy import select
    from ..models import Tenant
    result = await db.execute(select(Tenant).where(Tenant.tms_key_encrypted == settings.tms_api_key))
    tenant = result.scalar_one_or_none()
    if not tenant:
        return {"status": "accepted", "note": "tenant not found"}

    for event in events:
        await _upsert_event(db, tenant.id, event)
    await db.commit()

    logger.info("Webhook processed awb=%s events=%d", awb, len(events))
    return {"status": "accepted"}
