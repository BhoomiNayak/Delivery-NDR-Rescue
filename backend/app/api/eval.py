"""
Evaluator contract — only active when ENABLE_EVAL=true.
Routes: POST /api/eval/conversations, POST /api/eval/conversations/{id}/messages
"""
from __future__ import annotations
import uuid
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..models import (
    Conversation, Message, NDREvent, Shipment, Tenant, EvalRun,
)
from ..agent.orchestrator import process_turn
from ..workers.ingestion import _upsert_event

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/eval")


def _check_enabled():
    settings = get_settings()
    if not settings.enable_eval:
        raise HTTPException(status_code=404, detail="Not found")


class StartConversation(BaseModel):
    awb: str
    tms_api_key: str


class SendMessage(BaseModel):
    text: str


@router.post("/conversations")
async def start_eval_conversation(
    body: StartConversation,
    db: AsyncSession = Depends(get_db),
):
    _check_enabled()

    awb = body.awb
    tms_key = body.tms_api_key

    # Provision or reuse an isolated eval tenant
    result = await db.execute(
        select(Tenant).where(Tenant.name == f"eval:{tms_key[:8]}")
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        from ..models import Tenant as TenantModel
        tenant = TenantModel(
            name=f"eval:{tms_key[:8]}",
            tms_key_encrypted=tms_key,  # dev only: store plaintext
        )
        db.add(tenant)
        await db.flush()

    # Fetch the NDR for this AWB using the supplied key
    from ..integrations.tms.client import tms_request
    try:
        ndrs_resp = await tms_request(db, "GET", f"/v1/ndr?awb={awb}&status=open", tms_key)
        events = ndrs_resp.get("data") or []
        if not events:
            raise HTTPException(status_code=404, detail=f"No open NDR found for AWB {awb}")
        event = events[0]
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Eval: failed to fetch NDR for %s: %s", awb, exc)
        raise HTTPException(status_code=502, detail="TMS lookup failed")

    # Upsert the shipment and NDR
    await _upsert_event(db, tenant.id, event)
    await db.commit()

    # Find or create conversation
    result = await db.execute(
        select(NDREvent).where(NDREvent.tenant_id == tenant.id, NDREvent.awb == awb)
    )
    ndr_ev = result.scalar_one_or_none()
    if not ndr_ev:
        raise HTTPException(status_code=404, detail="NDR not found after import")

    # Check for existing eval run
    result = await db.execute(
        select(EvalRun).where(EvalRun.tenant_id == tenant.id, EvalRun.awb == awb)
    )
    eval_run = result.scalar_one_or_none()

    if eval_run:
        conv = await db.get(Conversation, eval_run.internal_conversation_id)
    else:
        # Create conversation
        lang = event.get("customer", {}).get("preferred_language") or "en"
        conv = Conversation(
            tenant_id=tenant.id,
            ndr_event_id=ndr_ev.id,
            awb=awb,
            state="contacted",
            language=lang,
            is_eval=True,
        )
        db.add(conv)
        await db.flush()

        # Send initial greeting
        greeting = _build_greeting(event, lang)
        seq_msg = Message(
            conversation_id=conv.id,
            tenant_id=tenant.id,
            seq=1,
            sender="bot",
            text_enc=greeting,
        )
        db.add(seq_msg)

        eval_run = EvalRun(
            conversation_id_external=str(uuid.uuid4()),
            tenant_id=tenant.id,
            internal_conversation_id=conv.id,
            awb=awb,
        )
        db.add(eval_run)
        await db.commit()

    result = await db.execute(
        select(Message).where(
            Message.conversation_id == conv.id,
            Message.sender.in_(["bot", "system"]),
        ).order_by(Message.seq)
    )
    bot_msgs = result.scalars().all()

    return {
        "conversation_id": eval_run.conversation_id_external,
        "messages": [{"text": m.text_enc} for m in bot_msgs],
    }


@router.post("/conversations/{conv_id}/messages")
async def eval_send_message(
    conv_id: str,
    body: SendMessage,
    db: AsyncSession = Depends(get_db),
):
    _check_enabled()

    # Resolve external conv ID → internal
    result = await db.execute(
        select(EvalRun).where(EvalRun.conversation_id_external == conv_id)
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conv = await db.get(Conversation, run.internal_conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Internal conversation missing")

    # Get TMS key
    tenant = await db.get(Tenant, run.tenant_id)
    tms_key = tenant.tms_key_encrypted or get_settings().tms_api_key

    # Count messages before
    result = await db.execute(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.seq)
    )
    before_count = len(result.scalars().all())

    # Process turn
    replies = await process_turn(db, conv, body.text, tms_key)

    # Also run TMS writes synchronously for eval (wait for verification)
    if replies and "being processed" in (replies[-1] if replies else ""):
        from ..workers.tms_writer import run_tms_writes
        for _ in range(5):
            n = await run_tms_writes(db, tms_key)
            if n:
                break

    # Return only new bot messages
    result = await db.execute(
        select(Message).where(
            Message.conversation_id == conv.id,
            Message.sender.in_(["bot", "system"]),
        ).order_by(Message.seq)
    )
    all_bot = result.scalars().all()
    new_msgs = [m for m in all_bot if m.seq > before_count]

    return {"messages": [{"text": m.text_enc} for m in new_msgs]}


def _build_greeting(event: dict, lang: str) -> str:
    from ..agent import templates as T
    reason = event.get("reason_code", "CUSTOMER_NOT_REACHABLE")
    items = event.get("items") or []
    items_str = ", ".join(i.get("name", "") for i in items) or "your order"
    brand = event.get("brand") or "Dellivery"
    city = (event.get("address") or {}).get("city") or "your city"
    amount = event.get("cod_amount", 0)

    templates_map = {
        "CUSTOMER_NOT_REACHABLE": T.GREETINGS["CUSTOMER_NOT_REACHABLE"],
        "FUTURE_DELIVERY_REQUESTED": T.GREETINGS["FUTURE_DELIVERY_REQUESTED"],
        "ADDRESS_ISSUE": T.GREETINGS["ADDRESS_ISSUE"],
        "CUSTOMER_REFUSED": T.GREETINGS["CUSTOMER_REFUSED"],
        "COD_NOT_READY": T.GREETINGS["COD_NOT_READY"],
    }
    tmpl = templates_map.get(reason, T.GREETINGS["CUSTOMER_NOT_REACHABLE"])
    return T.get(tmpl, lang, brand=brand, items=items_str, city=city, amount=amount)
