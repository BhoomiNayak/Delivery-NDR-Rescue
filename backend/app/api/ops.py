"""Ops/desk API — conversations, shipments, analytics, ingestion, health."""
from __future__ import annotations
import asyncio
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, func, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from ..database import get_db
from ..models import (
    Conversation, Message, NDREvent, Shipment, User,
    ProposedAction, TmsAction, ScheduledJob, Tenant,
    TimelineEvent, UsageRecord,
)
from ..api.auth import get_current_user
from ..services.timeline import record

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ops", dependencies=[Depends(get_current_user)])


# ── Conversations list ────────────────────────────────────────────────────────

@router.get("/conversations")
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    state: Optional[str] = None,
    language: Optional[str] = None,
    awb: Optional[str] = None,
    owner: Optional[str] = None,
    reason: Optional[str] = None,
):
    q = select(Conversation).where(
        Conversation.tenant_id == user.tenant_id,
        Conversation.is_eval == False,
    )
    if state:
        q = q.where(Conversation.state == state)
    if language:
        q = q.where(Conversation.language == language)
    if awb:
        q = q.where(Conversation.awb.ilike(f"%{awb}%"))
    if owner:
        q = q.where(Conversation.owner == owner)
    q = q.order_by(Conversation.updated_at.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(q)
    convs = result.scalars().all()

    out = []
    for c in convs:
        ndr = await db.get(NDREvent, c.ndr_event_id)
        out.append({**_serialize_conv(c), "reason_code": ndr.reason_code if ndr else None})
    return out


@router.get("/conversations/count")
async def count_conversations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    total = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == user.tenant_id,
            Conversation.is_eval == False,
        )
    )
    return {"total": total or 0}


# ── Single conversation ───────────────────────────────────────────────────────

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

    # Latest proposed action
    pa_result = await db.execute(
        select(ProposedAction).where(
            ProposedAction.conversation_id == conv_id,
        ).order_by(ProposedAction.revision.desc()).limit(1)
    )
    proposal = pa_result.scalar_one_or_none()

    return {
        **_serialize_conv(conv),
        "messages": [_msg_out(m) for m in messages],
        "shipment": _serialize_shipment(shipment) if shipment else None,
        "ndr": _serialize_ndr(ndr) if ndr else None,
        "proposal": _serialize_proposal(proposal) if proposal else None,
        "customer_link": f"/chat/{conv.customer_token}",
    }


# ── Takeover / release ────────────────────────────────────────────────────────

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
        raise HTTPException(status_code=409, detail="Conversation is in a terminal state")

    conv.owner = "human"
    conv.owner_user_id = user.id

    await record(db, tenant_id=user.tenant_id, event_type="OWNER_TAKEOVER",
                actor="agent", conversation_id=conv_id,
                ndr_event_id=conv.ndr_event_id,
                correlation_id=user.id,
                details={"role": user.role})

    # Cancel pending bot jobs for this conversation
    await db.execute(
        sa_update(ScheduledJob).where(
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
    await record(db, tenant_id=user.tenant_id, event_type="OWNER_RELEASE",
                actor="agent", conversation_id=conv_id,
                ndr_event_id=conv.ndr_event_id,
                correlation_id=user.id)
    await db.commit()
    return {"owner": "bot"}


# ── Human agent reply ─────────────────────────────────────────────────────────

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
    if conv.owner != "human":
        raise HTTPException(status_code=403, detail="Conversation not in human-owned mode")

    r = await db.execute(
        select(func.coalesce(func.max(Message.seq), 0)).where(
            Message.conversation_id == conv_id
        )
    )
    seq = (r.scalar_one() or 0) + 1
    msg = Message(
        conversation_id=conv_id,
        tenant_id=user.tenant_id,
        seq=seq,
        sender="human_agent",
        text_enc=body.text,
        created_at=datetime.utcnow(),
    )
    db.add(msg)
    await db.commit()
    return _msg_out(msg)


# ── SSE stream ────────────────────────────────────────────────────────────────

@router.get("/conversations/{conv_id}/stream")
async def conversation_stream(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conv_id)
    if not conv or conv.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404)

    async def generate():
        last_seq = 0
        result = await db.execute(
            select(Message).where(
                Message.conversation_id == conv_id
            ).order_by(Message.seq)
        )
        for m in result.scalars().all():
            yield f"data: {json.dumps(_msg_out(m))}\n\n"
            last_seq = m.seq
        for _ in range(120):
            await asyncio.sleep(1)
            result = await db.execute(
                select(Message).where(
                    Message.conversation_id == conv_id,
                    Message.seq > last_seq,
                ).order_by(Message.seq)
            )
            for m in result.scalars().all():
                yield f"data: {json.dumps(_msg_out(m))}\n\n"
                last_seq = m.seq

    return StreamingResponse(generate(), media_type="text/event-stream")


# ── Analytics ─────────────────────────────────────────────────────────────────

@router.get("/analytics/overview")
async def analytics_overview(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    tid = user.tenant_id
    total_ndrs = await db.scalar(
        select(func.count(NDREvent.id)).where(NDREvent.tenant_id == tid)
    ) or 0
    contacted = await db.scalar(
        select(func.count(NDREvent.id)).where(
            NDREvent.tenant_id == tid,
            NDREvent.outreach_dispatched_at.isnot(None),
        )
    ) or 0
    resolved = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == tid,
            Conversation.is_eval == False,
            Conversation.state == "verified",
        )
    ) or 0
    opted_out = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == tid,
            Conversation.is_eval == False,
            Conversation.state == "opted_out",
        )
    ) or 0
    handed_off = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == tid,
            Conversation.is_eval == False,
            Conversation.state == "handed_off",
        )
    ) or 0
    human_owned = await db.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.tenant_id == tid,
            Conversation.is_eval == False,
            Conversation.owner == "human",
        )
    ) or 0

    # Median resolution time: verified conversations vs their NDR attempted_at
    vc_result = await db.execute(
        select(Conversation).where(
            Conversation.tenant_id == tid,
            Conversation.is_eval == False,
            Conversation.state == "verified",
        ).limit(1000)
    )
    minutes: list[float] = []
    for c in vc_result.scalars().all():
        ndr = await db.get(NDREvent, c.ndr_event_id)
        if ndr and ndr.attempted_at and c.updated_at:
            delta = (c.updated_at - ndr.attempted_at).total_seconds() / 60
            if delta >= 0:
                minutes.append(delta)
    minutes.sort()
    median_minutes = round(minutes[len(minutes) // 2], 1) if minutes else None

    # ₹ cost per rescued shipment (estimated, from recorded model usage)
    cost_usd = await db.scalar(
        select(func.coalesce(
            func.sum(UsageRecord.input_cost_usd + UsageRecord.output_cost_usd), 0
        )).where(UsageRecord.tenant_id == tid)
    ) or 0
    cost_inr = round(float(cost_usd) * 83, 2)
    inr_per_rescued = round(cost_inr / max(resolved, 1), 2)

    return {
        "total_ndrs": total_ndrs,
        "contacted": contacted,
        "resolved": resolved,
        "opted_out": opted_out,
        "handed_off": handed_off,
        "human_owned": human_owned,
        "rescue_rate": round(resolved / max(total_ndrs, 1), 3),
        "contact_rate": round(contacted / max(total_ndrs, 1), 3),
        "median_resolution_minutes": median_minutes,
        "resolution_sample_size": len(minutes),
        "cost_inr_estimate": cost_inr,
        "inr_per_rescued_estimate": inr_per_rescued,
        "cost_basis": "estimated from recorded Gemini token usage at ₹83/USD; excludes infra and human time",
    }


@router.get("/analytics/by_reason")
async def analytics_by_reason(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(NDREvent.reason_code, func.count(NDREvent.id).label("count")).where(
            NDREvent.tenant_id == user.tenant_id
        ).group_by(NDREvent.reason_code)
    )
    return [{"reason": r, "count": c} for r, c in result.all()]


# ── Per-shipment timeline ─────────────────────────────────────────────────────

@router.get("/conversations/{conv_id}/timeline")
async def conversation_timeline(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Full append-only event timeline for the conversation's shipment."""
    from sqlalchemy import or_

    conv = await db.get(Conversation, conv_id)
    if not conv or conv.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404)

    ndr = await db.get(NDREvent, conv.ndr_event_id)

    q = select(TimelineEvent).where(
        TimelineEvent.tenant_id == user.tenant_id,
        or_(
            TimelineEvent.conversation_id == conv_id,
            *( [TimelineEvent.ndr_event_id == ndr.id] if ndr else [] ),
        ),
    ).order_by(TimelineEvent.occurred_at)

    result = await db.execute(q)
    events = result.scalars().all()
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "actor": e.actor,
            "correlation_id": e.correlation_id,
            "details": e.details_json or {},
            "occurred_at": e.occurred_at.isoformat(),
        }
        for e in events
    ]


# ── Ingestion trigger ─────────────────────────────────────────────────────────

@router.post("/ingest")
async def trigger_ingest(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Tenant).where(Tenant.id == user.tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant or not tenant.tms_key_encrypted:
        raise HTTPException(status_code=400, detail="No TMS key configured for this tenant")

    from ..workers.ingestion import ingest_ndrs
    from ..workers.polling import _create_outreach
    from ..integrations.tms.client import TMSError, BudgetExceeded
    import asyncio

    async def _run():
        from ..database import get_session_factory
        factory = get_session_factory()
        async with factory() as bg_db:
            try:
                await ingest_ndrs(bg_db, tenant.id, tenant.tms_key_encrypted)
                rounds = 0
                while rounds < 100:
                    from ..models import NDREvent as _NDR
                    pending = await bg_db.scalar(
                        select(func.count()).select_from(_NDR).where(
                            _NDR.tenant_id == tenant.id,
                            _NDR.outreach_status == "pending",
                        )
                    )
                    if not pending:
                        break
                    t_result = await bg_db.execute(select(Tenant).where(Tenant.id == tenant.id))
                    t = t_result.scalar_one()
                    await _create_outreach(bg_db, t)
                    rounds += 1
                logger.info("Background ingest+outreach complete for tenant %s", tenant.id)
            except Exception as exc:
                logger.exception("Background ingest failed for tenant %s: %s", tenant.id, exc)

    asyncio.create_task(_run())
    return {"status": "started", "message": "Ingest running in background — refresh conversations in ~30 seconds"}


@router.get("/health/tms")
async def tms_health(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Probe the TMS with the tenant's stored key and return connectivity status."""
    result = await db.execute(
        select(Tenant).where(Tenant.id == user.tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant or not tenant.tms_key_encrypted:
        return {"ok": False, "error": "No TMS key configured for this tenant"}

    from ..integrations.tms.client import tms_request, TMSError, BudgetExceeded
    try:
        data = await tms_request(db, "GET", "/v1/ndr?status=open&page=1&per_page=1",
                                 tenant.tms_key_encrypted)
        total = data.get("total") or data.get("count") or len(data.get("data", []))
        return {"ok": True, "tms_key_prefix": tenant.tms_key_encrypted[:8] + "…",
                "sample_total": total}
    except TMSError as exc:
        return {"ok": False, "tms_status": exc.status,
                "tms_key_prefix": tenant.tms_key_encrypted[:8] + "…",
                "error": exc.body[:300]}
    except BudgetExceeded as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ── Integration health ────────────────────────────────────────────────────────

@router.get("/health/integration")
async def integration_health(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    tid = user.tenant_id
    pending_writes = await db.scalar(
        select(func.count(ScheduledJob.id)).where(
            ScheduledJob.tenant_id == tid,
            ScheduledJob.purpose == "tms_write",
            ScheduledJob.status == "pending",
        )
    ) or 0
    failed_writes = await db.scalar(
        select(func.count(ScheduledJob.id)).where(
            ScheduledJob.tenant_id == tid,
            ScheduledJob.purpose == "tms_write",
            ScheduledJob.status == "failed",
        )
    ) or 0
    pending_optouts = await db.scalar(
        select(func.count(ScheduledJob.id)).where(
            ScheduledJob.tenant_id == tid,
            ScheduledJob.purpose == "opt_out_sync",
            ScheduledJob.status == "pending",
        )
    ) or 0
    return {
        "pending_tms_writes": pending_writes,
        "failed_tms_writes": failed_writes,
        "pending_opt_out_syncs": pending_optouts,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _serialize_conv(c: Conversation) -> dict:
    return {
        "id": c.id,
        "awb": c.awb,
        "state": c.state,
        "language": c.language,
        "owner": c.owner,
        "owner_user_id": c.owner_user_id,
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
        "items": s.items_json,
    }


def _serialize_ndr(n: NDREvent) -> dict:
    return {
        "ndr_id": n.ndr_id,
        "reason_code": n.reason_code,
        "attempt_no": n.attempt_no,
        "outreach_status": n.outreach_status,
        "attempted_at": n.attempted_at.isoformat() if n.attempted_at else None,
        "courier_remark": n.courier_remark,
    }


def _serialize_proposal(p: ProposedAction) -> dict:
    return {
        "id": p.id,
        "action_type": p.action_type,
        "revision": p.revision,
        "status": p.status,
        "payload": p.payload_json,
        "confirmed_at": p.confirmed_at.isoformat() if p.confirmed_at else None,
    }
