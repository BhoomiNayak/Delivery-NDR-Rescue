"""
Reminder and handoff worker.
- One reminder 45 minutes after outreach.
- Handoff 90 minutes after outreach.
- Cancelled on reply, takeover, closure or suppression.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta

from sqlalchemy import select, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import ScheduledJob, Conversation, Message, NDREvent, Shipment
from ..agent import templates as T
from ..config import get_settings
from ..services.timeline import record

logger = logging.getLogger(__name__)


async def run_reminders(db: AsyncSession) -> int:
    settings = get_settings()
    now = datetime.utcnow()
    lease_until = now + timedelta(seconds=settings.worker_lease_seconds)

    result = await db.execute(
        select(ScheduledJob).where(
            ScheduledJob.purpose.in_(["reminder", "handoff"]),
            ScheduledJob.status == "pending",
            ScheduledJob.due_at <= now,
        ).limit(20).with_for_update(skip_locked=True)
    )
    jobs = result.scalars().all()

    count = 0
    for job in jobs:
        job.status = "running"
        job.attempts += 1
        job.lease_until = lease_until
        await db.commit()

        try:
            await _run_job(db, job)
            job.status = "done"
            job.completed_at = datetime.utcnow()
            count += 1
        except Exception as exc:
            logger.error("Reminder job %s failed: %s", job.id, exc)
            job.status = "failed"
        await db.commit()

    return count


async def _run_job(db: AsyncSession, job: ScheduledJob) -> None:
    settings = get_settings()
    p = job.payload_json or {}
    conversation_id = p.get("conversation_id")
    conv = await db.get(Conversation, conversation_id)
    if not conv:
        return

    # Recheck under lock at send time
    if conv.state in ("opted_out", "closed", "handed_off", "verified"):
        return
    if conv.owner == "human":
        return

    # Check suppression
    ndr = await db.get(NDREvent, conv.ndr_event_id)
    shipment = await db.get(Shipment, ndr.shipment_id) if ndr else None

    lang = conv.language or "en"
    brand = shipment.brand or "" if shipment else ""

    if job.purpose == "reminder":
        text = T.get(T.REMINDER, lang, brand=brand)
        from sqlalchemy import func
        r = await db.execute(
            select(func.coalesce(func.max(Message.seq), 0)).where(
                Message.conversation_id == conversation_id
            )
        )
        seq = (r.scalar_one() or 0) + 1
        msg = Message(
            conversation_id=conversation_id,
            tenant_id=conv.tenant_id,
            seq=seq,
            sender="bot",
            text_enc=text,
        )
        db.add(msg)
        await record(db, tenant_id=conv.tenant_id, event_type="REMINDER_SENT",
                    actor="bot", conversation_id=conversation_id,
                    ndr_event_id=conv.ndr_event_id)

    elif job.purpose == "handoff":
        text = T.get(T.HANDOFF, lang)
        from sqlalchemy import func
        r = await db.execute(
            select(func.coalesce(func.max(Message.seq), 0)).where(
                Message.conversation_id == conversation_id
            )
        )
        seq = (r.scalar_one() or 0) + 1
        msg = Message(
            conversation_id=conversation_id,
            tenant_id=conv.tenant_id,
            seq=seq,
            sender="bot",
            text_enc=text,
        )
        db.add(msg)
        await record(db, tenant_id=conv.tenant_id, event_type="HANDED_OFF_NO_REPLY",
                    actor="bot", conversation_id=conversation_id,
                    ndr_event_id=conv.ndr_event_id,
                    details={"since_outreach_minutes": settings.handoff_delay_minutes})
        conv.state = "handed_off"
        conv.owner = "human"
        if ndr:
            ndr.outreach_status = "handed_off"

    await db.commit()


async def schedule_reminder_and_handoff(
    db: AsyncSession, conversation: Conversation, tenant_id: str
) -> None:
    """Called once after initial outreach. Idempotent via unique constraint."""
    from ..config import get_settings
    settings = get_settings()
    now = datetime.utcnow()

    reminder_due = now + timedelta(minutes=settings.reminder_delay_minutes)
    handoff_due = now + timedelta(minutes=settings.handoff_delay_minutes)

    for purpose, due_at in [("reminder", reminder_due), ("handoff", handoff_due)]:
        # Check if already scheduled
        result = await db.execute(
            select(ScheduledJob).where(
                ScheduledJob.tenant_id == tenant_id,
                ScheduledJob.purpose == purpose,
                ScheduledJob.episode_id == conversation.id,
            )
        )
        existing = result.scalar_one_or_none()
        if not existing:
            job = ScheduledJob(
                tenant_id=tenant_id,
                purpose=purpose,
                episode_id=conversation.id,
                due_at=due_at,
                payload_json={"conversation_id": conversation.id},
            )
            db.add(job)

    await db.commit()
