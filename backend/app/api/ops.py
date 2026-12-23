"""Ops/desk API: conversations, shipments, takeover, notes, analytics."""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from ..database import get_db
from ..models import (
    Conversation, Message, NDREvent, Shipment, User,
    ProposedAction, TmsAction, ScheduledJob,
)
from ..api.auth import get_current_user

router = APIRouter(prefix="/api/ops", dependencies=[Depends(get_current_user)])


# ── Conversations ─────────────────────────────────────────────────────────────

@router.get("/conversations")
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    state: Optional[str] = None,
    language: Optional[str] = None,
    awb: Optional[str] = None,
):
    q = select(Conversation).where(Conversation.tenant_id == user.tenant_id)
    if state:
        q = q.where(Conversation.state == state)
    if language:
        q = q.where(Conversation.language == language)
    if awb:
        q = q.where(Conversation.awb.ilike(f"%{awb}%"))
    q = q.order_by(Conversation.updated_at.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(q)
    convs = result.scalars().all()
    return [_serialize_conv(c) for c in convs]


@router.get("/conversations/{conv_id}")
async def get_conversation(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conv_id)
    if not conv or conv.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404)

    result = await db.execute(
        select(Message).where(Message.conversation_id == conv_id).order_by(Message.seq)
    )
    messages = result.scalars().all()

    ndr = await db.get(NDREvent, conv.ndr_event_id)
    shipment = await db.get(Shipment, ndr.shipment_id) if ndr else None

    return {
        **_serialize_conv(conv),
        "messages": [_msg_out(m) for m in messages],
        "shipment": _serialize_shipment(shipment) if shipment else None,
        "ndr": _serialize_ndr(ndr) if ndr else None,
    }


class TakeoverBody(BaseModel):
    pass


@router.post("/conversations/{conv_id}/takeover")
async def takeover(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conv_id)
    if not conv or conv.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404)
    if conv.state in ("opted_out", "closed"):
        raise HTTPException(status_code=409, detail="Conversation is terminal")

    conv.owner = "human"
    conv.owner_user_id = user.id

    # Cancel pending bot jobs
    from sqlalchemy import update as su
    await db.execute(
        su(ScheduledJob).where(
            ScheduledJob.tenant_id == user.tenant_id,
            ScheduledJob.episode_id == conv_id,
            ScheduledJob.status == "pending",
            ScheduledJob.purpose.in_(["reminder", "handoff"]),
        ).values(status="cancelled")
    )
    await db.commit()
    return {"owner": "human", "owner_user_id": user.id}


@router.post("/conversations/{conv_id}/release")
async def release(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conv_id)
    if not conv or conv.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404)
    conv.owner = "bot"
    conv.owner_user_id = None
    await db.commit()
    return {"owner": "bot"}


class ReplyBody(BaseModel):
    text: str


@router.post("/conversations/{conv_id}/messages")
async def agent_reply(
    conv_id: str,
    body: ReplyBody,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conv_id)
    if not conv or conv.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404)
    if conv.owner != "human" or conv.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Not the current owner")

    result = await db.execute(
        select(func.coalesce(func.max(Message.seq), 0)).where(Message.conversation_id == conv_id)
    )
    seq = (result.scalar_one() or 0) + 1
    msg = Message(
        conversation_id=conv_id,
        tenant_id=user.tenant_id,
        seq=seq,
        sender="human_agent",
        text_enc=body.text,
    )
    db.add(msg)
    await db.commit()
    return _msg_out(msg)


# ── Analytics ─────────────────────────────────────────────────────────────────

@router.get("/analytics/overview")
async def analytics_overview(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    tenant_id = user.tenant_id

    total_ndrs = await db.scalar(
        select(func.count(NDREvent.id)).where(NDREvent.tenant_id == tenant_id)
    )
    contacted = await db.scalar(
        select(func.count(NDREvent.id)).where(
            NDREvent.tenant_id == tenant_id,
            NDREvent.outreach_dispatched_at.isnot(None),
        )
    )
    resolved = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == tenant_id,
            Conversation.state.in_(["verified", "opted_out", "closed"]),
        )
    )
    opted_out = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == tenant_id,
            Conversation.state == "opted_out",
        )
    )

    return {
        "total_ndrs": total_ndrs or 0,
        "contacted": contacted or 0,
        "resolved": resolved or 0,
        "opted_out": opted_out or 0,
        "rescue_rate": round((resolved or 0) / max(total_ndrs or 1, 1), 3),
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _serialize_conv(c: Conversation) -> dict:
    return {
        "id": c.id,
        "awb": c.awb,
        "state": c.state,
        "language": c.language,
        "owner": c.owner,
        "proposal_revision": c.proposal_revision,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


def _msg_out(m: Message) -> dict:
    return {
        "id": m.id,
        "seq": m.seq,
        "sender": m.sender,
        "text": m.text_enc,
        "created_at": m.created_at.isoformat(),
    }


def _serialize_shipment(s: Shipment) -> dict:
    return {
        "awb": s.awb,
        "brand": s.brand,
        "status": s.status,
        "payment_mode": s.payment_mode,
        "cod_amount": s.cod_amount,
        "address": s.address_json,
        "opted_out": s.opted_out,
    }


def _serialize_ndr(n: NDREvent) -> dict:
    return {
        "ndr_id": n.ndr_id,
        "reason_code": n.reason_code,
        "attempt_no": n.attempt_no,
        "outreach_status": n.outreach_status,
        "attempted_at": n.attempted_at.isoformat() if n.attempted_at else None,
    }
