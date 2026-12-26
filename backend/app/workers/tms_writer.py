"""
TMS write worker: claims confirmed proposed actions and executes them.
Implements the safe write protocol from ARCHITECTURE.md §5.
"""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import ScheduledJob, ProposedAction, TmsAction, Conversation, NDREvent, Message
from ..integrations.tms import (
    schedule_reattempt, update_address, switch_to_prepaid, initiate_rto, opt_out, get_shipment,
)
from ..integrations.tms.adapters import (
    ReattemptRequest, AddressRequest, PaymentModeRequest, RtoRequest,
)
from ..integrations.tms.client import TMSError, BudgetExceeded
from ..agent import templates as T
from ..config import get_settings
from ..services.timeline import record

logger = logging.getLogger(__name__)


async def run_tms_writes(db: AsyncSession, tms_api_key: str) -> int:
    """
    Claim and execute pending tms_write jobs.
    Returns the number of jobs processed.
    """
    settings = get_settings()
    now = datetime.utcnow()
    lease_until = now + timedelta(seconds=settings.worker_lease_seconds)

    # Find claimable jobs
    result = await db.execute(
        select(ScheduledJob).where(
            ScheduledJob.purpose == "tms_write",
            ScheduledJob.status == "pending",
            ScheduledJob.due_at <= now,
        ).limit(10).with_for_update(skip_locked=True)
    )
    jobs = result.scalars().all()

    count = 0
    for job in jobs:
        job.status = "running"
        job.attempts += 1
        job.lease_until = lease_until
        await db.commit()

        try:
            await _execute_write(db, job, tms_api_key)
            job.status = "done"
            job.completed_at = datetime.utcnow()
            count += 1
        except BudgetExceeded:
            logger.warning("Budget exceeded for job %s, requeueing", job.id)
            job.status = "pending"
            job.due_at = datetime.utcnow() + timedelta(seconds=65)
        except Exception as exc:
            logger.error("Write job %s failed: %s", job.id, exc)
            job.status = "failed"
        await db.commit()

    return count


async def _execute_write(db: AsyncSession, job: ScheduledJob, tms_api_key: str) -> None:
    p = job.payload_json
    proposed_id = p["proposed_action_id"]
    action_type = p["action_type"]
    awb = p["awb"]
    payload = p["payload"]
    idem_key = p["idempotency_key"]

    # Load proposed action
    proposed = await db.get(ProposedAction, proposed_id)
    if not proposed or proposed.status not in ("confirmed",):
        logger.info("Skipping job %s: proposal %s status=%s", job.id, proposed_id, proposed.status if proposed else "missing")
        return

    # Create or reuse TmsAction
    result = await db.execute(
        select(TmsAction).where(TmsAction.proposed_action_id == proposed_id)
    )
    tms_action = result.scalar_one_or_none()
    if not tms_action:
        tms_action = TmsAction(
            proposed_action_id=proposed_id,
            tenant_id=proposed.tenant_id,
            awb=awb,
            action_type=action_type,
            idempotency_key=idem_key,
        )
        db.add(tms_action)
        await db.flush()

    tms_action.attempts += 1
    tms_action.last_attempted_at = datetime.utcnow()
    proposed.status = "dispatched"
    await record(db, tenant_id=proposed.tenant_id, event_type="TMS_DISPATCHED",
                actor="system", conversation_id=proposed.conversation_id,
                correlation_id=tms_action.id,
                details={"action_type": action_type,
                         "attempt": tms_action.attempts,
                         "idempotency_key_reused": True})
    await db.commit()

    # Execute
    try:
        response = await _call_tms(db, tms_api_key, action_type, awb, payload, idem_key)
        tms_action.result = "verified"
        tms_action.response_json = response if isinstance(response, dict) else response.__dict__
        tms_action.verified_at = datetime.utcnow()
        proposed.status = "verified"
        await record(db, tenant_id=proposed.tenant_id, event_type="TMS_VERIFIED",
                    actor="tms", conversation_id=proposed.conversation_id,
                    correlation_id=tms_action.id,
                    details={"action_type": action_type, "result": "verified"})
        await db.commit()

        # Send confirmation message to conversation
        await _send_verified_reply(db, p["conversation_id"], action_type, payload, proposed.tenant_id)

    except TMSError as exc:
        if exc.status in (409, 422):
            # Conflict or validation error — reconcile
            await _reconcile(db, tms_api_key, tms_action, proposed, awb, idem_key, payload)
        else:
            tms_action.result = "unknown"
            proposed.status = "dispatched"  # keep for reconciliation
            await db.commit()
            raise
    except Exception:
        tms_action.result = "unknown"
        await db.commit()
        raise


async def _call_tms(
    db: AsyncSession, api_key: str, action_type: str, awb: str, payload: dict, idem_key: str
):
    if action_type == "reattempt":
        req = ReattemptRequest(**payload)
        return await schedule_reattempt(db, api_key, awb, req, idem_key)
    elif action_type == "address":
        req = AddressRequest(**payload)
        return await update_address(db, api_key, awb, req, idem_key)
    elif action_type == "prepaid":
        return await switch_to_prepaid(db, api_key, awb, idem_key)
    elif action_type == "rto":
        return await initiate_rto(db, api_key, awb, payload.get("reason", "customer_requested"), idem_key)
    elif action_type == "opt_out":
        return await opt_out(db, api_key, awb, idem_key)
    else:
        raise ValueError(f"Unknown action_type: {action_type}")


async def _reconcile(
    db: AsyncSession, api_key: str, tms_action: TmsAction,
    proposed: ProposedAction, awb: str, idem_key: str, payload: dict,
) -> None:
    """Read fresh shipment state and decide: already applied, needs retry, or escalate."""
    try:
        ship = await get_shipment(db, api_key, awb)
    except Exception:
        tms_action.result = "unknown"
        proposed.status = "failed"
        await db.commit()
        return

    action_type = proposed.action_type
    already_applied = False

    if action_type == "reattempt" and ship.next_attempt:
        na = ship.next_attempt
        already_applied = (
            na.get("date") == payload.get("date") and na.get("slot") == payload.get("slot")
        )
    elif action_type == "address" and ship.address:
        already_applied = ship.address.get("pincode") == payload.get("pincode")
    elif action_type == "prepaid":
        already_applied = ship.payment_mode == "prepaid"
    elif action_type == "opt_out":
        already_applied = ship.opted_out

    if already_applied:
        tms_action.result = "verified"
        tms_action.verified_at = datetime.utcnow()
        proposed.status = "verified"
        await record(db, tenant_id=proposed.tenant_id, event_type="RECONCILE_VERIFIED",
                    actor="system", conversation_id=proposed.conversation_id,
                    correlation_id=tms_action.id,
                    details={"action_type": proposed.action_type})
    else:
        tms_action.result = "conflict"
        proposed.status = "failed"
        await record(db, tenant_id=proposed.tenant_id, event_type="RECONCILE_CONFLICT",
                    actor="system", conversation_id=proposed.conversation_id,
                    correlation_id=tms_action.id,
                    details={"action_type": proposed.action_type})
    await db.commit()


async def _send_verified_reply(
    db: AsyncSession, conversation_id: str, action_type: str, payload: dict, tenant_id: str,
) -> None:
    conv = await db.get(Conversation, conversation_id)
    if not conv or conv.state in ("opted_out", "closed"):
        return

    lang = conv.language or "en"
    from ..agent.date_utils import format_date, weekday_name
    from datetime import date as DateType

    if action_type == "reattempt":
        d = DateType.fromisoformat(payload["date"])
        text = T.get(T.VERIFIED_REATTEMPT, lang, date=format_date(d), weekday=weekday_name(d), slot=payload["slot"])
    elif action_type == "address":
        text = T.get(T.VERIFIED_ADDRESS, lang)
    elif action_type == "prepaid":
        text = T.get(T.VERIFIED_PREPAID, lang)
    else:
        text = T.get(T.PENDING, lang)

    conv.state = "verified"

    from sqlalchemy import func
    r = await db.execute(
        select(func.coalesce(func.max(Message.seq), 0)).where(Message.conversation_id == conversation_id)
    )
    seq = (r.scalar_one() or 0) + 1
    msg = Message(
        conversation_id=conversation_id,
        tenant_id=tenant_id,
        seq=seq,
        sender="bot",
        text_enc=text,
    )
    db.add(msg)
    await db.commit()
