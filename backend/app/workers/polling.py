"""
NDR polling worker.
Runs every WORKER_POLL_INTERVAL_SECONDS. Polls all tenants page by page,
checkpoints completed pages, deduplicates by tenant+NDR ID.
Also creates initial outreach conversations for newly ingested NDRs.
"""
from __future__ import annotations
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Tenant, NDREvent, Conversation, Message, Shipment
from ..workers.ingestion import ingest_ndrs
from ..workers.reminder import schedule_reminder_and_handoff
from ..safety.suppression import is_suppressed
from ..agent import templates as T

logger = logging.getLogger(__name__)


async def run_polling_cycle(db: AsyncSession) -> int:
    """Poll all tenants and ingest new NDRs. Returns count of new NDRs."""
    result = await db.execute(select(Tenant))
    tenants = result.scalars().all()
    total_new = 0
    for tenant in tenants:
        if not tenant.tms_key_encrypted:
            continue
        try:
            summary = await ingest_ndrs(db, tenant.id, tenant.tms_key_encrypted)
            total_new += summary.get("new", 0)
            # Create outreach for new eligible NDRs
            await _create_outreach(db, tenant)
        except Exception as exc:
            logger.error("Polling failed for tenant %s: %s", tenant.id, exc)
    return total_new


async def _create_outreach(db: AsyncSession, tenant) -> None:
    """
    For each NDR that has no conversation yet, create one and dispatch the greeting.
    Checks suppression before creating anything.
    """
    # Find NDRs without a conversation
    result = await db.execute(
        select(NDREvent).where(
            NDREvent.tenant_id == tenant.id,
            NDREvent.outreach_status == "pending",
        ).limit(50)
    )
    ndrs = result.scalars().all()

    for ndr in ndrs:
        # Check for existing conversation
        existing = await db.execute(
            select(Conversation).where(
                Conversation.tenant_id == tenant.id,
                Conversation.ndr_event_id == ndr.id,
            )
        )
        if existing.scalar_one_or_none():
            continue

        ship = await db.get(Shipment, ndr.shipment_id)
        if not ship:
            continue

        # Suppression check
        if ship.customer_phone_enc:
            suppressed = await is_suppressed(db, tenant.id, ship.customer_phone_enc)
            if suppressed:
                ndr.outreach_status = "opted_out"
                await db.commit()
                continue

        lang = ship.preferred_language or "en"
        items = ship.items_json or []
        items_str = ", ".join(i.get("name", "") for i in items) or "your order"
        brand = ship.brand or "Dellivery"
        city = (ship.address_json or {}).get("city") or ""
        amount = ship.cod_amount or 0

        reason_templates = {
            "CUSTOMER_NOT_REACHABLE": T.GREETINGS["CUSTOMER_NOT_REACHABLE"],
            "FUTURE_DELIVERY_REQUESTED": T.GREETINGS["FUTURE_DELIVERY_REQUESTED"],
            "ADDRESS_ISSUE": T.GREETINGS["ADDRESS_ISSUE"],
            "CUSTOMER_REFUSED": T.GREETINGS["CUSTOMER_REFUSED"],
            "COD_NOT_READY": T.GREETINGS["COD_NOT_READY"],
        }
        tmpl = reason_templates.get(ndr.reason_code, T.GREETINGS["CUSTOMER_NOT_REACHABLE"])
        # Add language chooser if language unknown
        greeting = T.get(tmpl, lang, brand=brand, items=items_str, city=city, amount=amount)
        if not ship.preferred_language:
            greeting += "\n\n" + T.get(T.LANGUAGE_CHOOSER, lang)

        # Create conversation
        import uuid
        conv = Conversation(
            tenant_id=tenant.id,
            ndr_event_id=ndr.id,
            awb=ndr.awb,
            state="contacted",
            language=lang,
            owner="bot",
            proposal_revision=0,
            customer_token=str(uuid.uuid4()),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(conv)
        await db.flush()

        msg = Message(
            conversation_id=conv.id,
            tenant_id=tenant.id,
            seq=1,
            sender="bot",
            text_enc=greeting,
            language=lang,
            created_at=datetime.utcnow(),
        )
        db.add(msg)

        ndr.outreach_status = "dispatched"
        ndr.outreach_dispatched_at = datetime.utcnow()

        # Schedule reminder and handoff
        await schedule_reminder_and_handoff(db, conv, tenant.id)

        from ..services.timeline import record
        await record(db, tenant_id=tenant.id, event_type="OUTREACH_DISPATCHED",
                    actor="bot", ndr_event_id=ndr.id, conversation_id=conv.id,
                    details={"language": lang, "reason_code": ndr.reason_code})
        await db.commit()
        logger.info("Created outreach for NDR %s AWB %s", ndr.ndr_id, ndr.awb)
