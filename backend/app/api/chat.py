"""
Customer chat API.
Customers access via a scoped, unguessable token (no dashboard login required).
Tokens are created when a conversation is first created for an NDR.
"""
from __future__ import annotations
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Conversation, Message, NDREvent, Shipment, Tenant
from ..agent.orchestrator import process_turn
from ..config import get_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat")


async def _load_conversation(token: str, db: AsyncSession) -> Conversation:
    result = await db.execute(
        select(Conversation).where(Conversation.customer_token == token)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return conv


async def _get_tms_key(conv: Conversation, db: AsyncSession) -> str:
    result = await db.execute(
        select(Tenant).where(Tenant.id == conv.tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if tenant and tenant.tms_key_encrypted:
        return tenant.tms_key_encrypted
    return get_settings().tms_api_key


def _msg_out(m: Message) -> dict:
    return {
        "id": m.id,
        "seq": m.seq,
        "sender": m.sender,
        "text": m.text_enc,
        "created_at": m.created_at.isoformat(),
    }


@router.get("/{token}")
async def get_chat(token: str, db: AsyncSession = Depends(get_db)):
    """Load conversation state and all messages for the customer view."""
    conv = await _load_conversation(token, db)

    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.seq)
    )
    messages = result.scalars().all()

    # Load shipment for context (masked — no raw PII to customer)
    ndr = await db.get(NDREvent, conv.ndr_event_id)
    shipment = await db.get(Shipment, ndr.shipment_id) if ndr else None

    return {
        "conversation_id": conv.id,
        "state": conv.state,
        "language": conv.language,
        "brand": shipment.brand if shipment else None,
        "messages": [_msg_out(m) for m in messages if m.sender in ("bot", "human_agent", "system")],
    }


class ChatIn(BaseModel):
    text: str


@router.post("/{token}/messages")
async def post_message(
    token: str,
    body: ChatIn,
    db: AsyncSession = Depends(get_db),
):
    """Customer sends a message. Returns only the new bot replies."""
    conv = await _load_conversation(token, db)

    if not body.text or not body.text.strip():
        raise HTTPException(status_code=400, detail="Empty message")

    tms_key = await _get_tms_key(conv, db)

    # Count messages before the turn
    count_before = await db.scalar(
        select(func.count(Message.id)).where(
            Message.conversation_id == conv.id,
            Message.sender.in_(("bot", "human_agent", "system")),
        )
    ) or 0

    # Process the turn through the orchestrator
    replies = await process_turn(db, conv, body.text.strip(), tms_key)

    # Also run TMS writes synchronously if any were queued
    # (keeps the eval and customer flows responsive without a separate worker cycle)
    from ..workers.tms_writer import run_tms_writes
    if replies:
        for _ in range(3):
            n = await run_tms_writes(db, tms_key)
            if n:
                # Reload replies to include the verified confirmation message
                result = await db.execute(
                    select(Message)
                    .where(
                        Message.conversation_id == conv.id,
                        Message.sender.in_(("bot", "human_agent", "system")),
                    )
                    .order_by(Message.seq)
                )
                all_bot = result.scalars().all()
                new_msgs = [_msg_out(m) for m in all_bot if m.seq > count_before]
                return {"new_replies": [m["text"] for m in new_msgs], "messages": new_msgs}
            break

    return {"new_replies": replies, "messages": []}
