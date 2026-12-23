"""
Customer chat API.
Customers access via a scoped, unguessable token (no dashboard login).
"""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Conversation, Message, NDREvent, Shipment
from ..agent.orchestrator import process_turn
from ..config import get_settings

router = APIRouter(prefix="/api/chat")


class ChatMessageIn(BaseModel):
    text: str


class ChatMessageOut(BaseModel):
    id: str
    sender: str
    text: str
    created_at: str


class ConversationOut(BaseModel):
    conversation_id: str
    state: str
    language: str
    messages: list[ChatMessageOut]


async def _get_conversation_by_token(token: str, db: AsyncSession) -> Conversation:
    result = await db.execute(
        select(Conversation).where(Conversation.customer_token == token)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/{token}", response_model=ConversationOut)
async def get_chat(token: str, db: AsyncSession = Depends(get_db)):
    conv = await _get_conversation_by_token(token, db)
    return _serialize(conv)


@router.post("/{token}/messages")
async def post_message(
    token: str,
    body: ChatMessageIn,
    db: AsyncSession = Depends(get_db),
):
    conv = await _get_conversation_by_token(token, db)

    # Get TMS key for this tenant
    result = await db.execute(
        select(NDREvent).where(NDREvent.id == conv.ndr_event_id)
    )
    ndr = result.scalar_one_or_none()
    tenant_id = conv.tenant_id

    # For demo/dev, use the global TMS key
    settings = get_settings()
    tms_key = settings.tms_api_key

    replies = await process_turn(db, conv, body.text, tms_key)

    # Reload messages
    await db.refresh(conv)
    result = await db.execute(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.seq)
    )
    messages = result.scalars().all()

    return {
        "messages": [
            {"id": m.id, "sender": m.sender, "text": m.text_enc, "created_at": m.created_at.isoformat()}
            for m in messages
            if m.sender in ("bot", "system", "human_agent")
            and m.seq > (len(messages) - len(replies) - 1)
        ],
        "new_replies": replies,
    }


def _serialize(conv: Conversation) -> dict:
    return {
        "conversation_id": conv.id,
        "state": conv.state,
        "language": conv.language,
        "messages": [],
    }
