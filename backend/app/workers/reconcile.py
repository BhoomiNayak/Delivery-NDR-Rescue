"""
Reconciliation worker.
Finds TmsAction records stuck in result='unknown' and resolves them by
reading fresh shipment state. Called from the main worker loop.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import TmsAction, ProposedAction, Conversation, Message
from ..integrations.tms.service import get_shipment
from ..integrations.tms.client import TMSError, BudgetExceeded
from ..agent import templates as T

logger = logging.getLogger(__name__)


async def run_reconciliation(db: AsyncSession, tms_api_key: str) -> int:
    """
    For each TmsAction with result='unknown' older than 2 minutes,
    read fresh TMS state and decide if the action was already applied.
    Returns the number of actions resolved.
    """
    cutoff = datetime.utcnow() - timedelta(minutes=2)

    result = await db.execute(
        select(TmsAction).where(
            TmsAction.result == "unknown",
            TmsAction.last_attempted_at <= cutoff,
        ).limit(10)
    )
    actions = result.scalars().all()

    resolved = 0
    for ta in actions:
        try:
            ship = await get_shipment(db, tms_api_key, ta.awb)
        except (TMSError, BudgetExceeded, Exception) as exc:
            logger.warning("Reconcile: failed to fetch shipment %s: %s", ta.awb, exc)
            continue

        proposed = await db.get(ProposedAction, ta.proposed_action_id)
        if not proposed:
            continue

        payload = proposed.payload_json or {}
        already_applied = False

        if ta.action_type == "reattempt":
            na = ship.next_attempt or {}
            already_applied = (
                na.get("date") == payload.get("date") and
                na.get("slot") == payload.get("slot")
            )
        elif ta.action_type == "address":
            already_applied = (ship.address or {}).get("pincode") == payload.get("pincode")
        elif ta.action_type == "prepaid":
            already_applied = ship.payment_mode == "prepaid"
        elif ta.action_type == "rto":
            already_applied = ship.status in ("RTO", "RTO_INITIATED", "RETURNED")
        elif ta.action_type == "opt_out":
            already_applied = ship.opted_out

        if already_applied:
            ta.result = "verified"
            ta.verified_at = datetime.utcnow()
            proposed.status = "verified"
            await db.commit()
            # Send verification message if conversation still active
            await _send_verification(db, proposed)
            resolved += 1
            logger.info("Reconcile: verified %s %s", ta.action_type, ta.awb)
        else:
            # Action not found and no conflict — escalate to ops
            ta.result = "conflict"
            proposed.status = "failed"
            await db.commit()
            logger.warning("Reconcile: conflict for %s %s — escalating", ta.action_type, ta.awb)

    return resolved


async def _send_verification(db: AsyncSession, proposed: ProposedAction) -> None:
    conv = await db.get(Conversation, proposed.conversation_id)
    if not conv or conv.state in ("opted_out", "closed"):
        return

    lang = conv.language or "en"
    payload = proposed.payload_json or {}

    if proposed.action_type == "reattempt":
        from datetime import date as DateType
        from ..agent.date_utils import format_date, weekday_name
        try:
            d = DateType.fromisoformat(payload["date"])
            text = T.get(T.VERIFIED_REATTEMPT, lang,
                         date=format_date(d), weekday=weekday_name(d), slot=payload["slot"])
        except Exception:
            text = T.get(T.PENDING, lang)
    elif proposed.action_type == "address":
        text = T.get(T.VERIFIED_ADDRESS, lang)
    elif proposed.action_type == "prepaid":
        text = T.get(T.VERIFIED_PREPAID, lang)
    else:
        return

    conv.state = "verified"

    from sqlalchemy import select as sa_select, func
    r = await db.execute(
        sa_select(func.coalesce(func.max(Message.seq), 0)).where(
            Message.conversation_id == conv.id
        )
    )
    seq = (r.scalar_one() or 0) + 1
    msg = Message(
        conversation_id=conv.id,
        tenant_id=conv.tenant_id,
        seq=seq,
        sender="bot",
        text_enc=text,
        created_at=datetime.utcnow(),
    )
    db.add(msg)
    await db.commit()
