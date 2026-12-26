"""
Conversation orchestrator.
Serializes turns, enforces STOP, routes intents, produces replies.
All decision logic stays in code. The model only classifies intent.
"""
from __future__ import annotations
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import (
    Conversation, Message, ProposedAction, TmsAction,
    NDREvent, Shipment, ScheduledJob, OptOut, UsageRecord,
)
from ..safety.redaction import redact_text, RedactionMap, resolve_placeholder
from ..safety.suppression import is_suppressed, suppress_customer
from ..config import get_settings
from .schemas import ModelOutput
from .llm import classify_intent
from .date_utils import resolve_offset, is_valid_date, format_date, weekday_name, now_ist, date_invalid_reason
from . import templates as T
from ..services.timeline import record
from ..integrations.tms import check_serviceability

logger = logging.getLogger(__name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_lang(conv: Conversation) -> str:
    return conv.language or "en"


async def _next_seq(db: AsyncSession, conversation_id: str) -> int:
    from sqlalchemy import func
    r = await db.execute(
        select(func.coalesce(func.max(Message.seq), 0)).where(
            Message.conversation_id == conversation_id
        )
    )
    return (r.scalar_one() or 0) + 1


async def _add_message(
    db: AsyncSession,
    conversation: Conversation,
    sender: str,
    text: str,
) -> Message:
    seq = await _next_seq(db, conversation.id)
    msg = Message(
        conversation_id=conversation.id,
        tenant_id=conversation.tenant_id,
        seq=seq,
        sender=sender,
        text_enc=text,
        language=conversation.language,
    )
    db.add(msg)
    return msg


# ── State transition checks ───────────────────────────────────────────────────

TERMINAL_STATES = {"opted_out", "closed", "handed_off"}

def _is_terminal(conv: Conversation) -> bool:
    return conv.state in TERMINAL_STATES


# Fix B: build a short context string from the last N bot messages so the LLM
# can correctly classify bare confirmations ("yes", "haan") and corrections.
async def _build_context(db: AsyncSession, conversation_id: str, limit: int = 3) -> str:
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.sender == "bot")
        .order_by(Message.seq.desc())
        .limit(limit)
    )
    msgs = list(reversed(result.scalars().all()))
    if not msgs:
        return ""
    return "Recent bot messages:\n" + "\n".join(f"- {m.text_enc}" for m in msgs)


# ── Main entry point ──────────────────────────────────────────────────────────

async def process_turn(
    db: AsyncSession,
    conversation: Conversation,
    customer_text: str,
    tms_api_key: str,
) -> list[str]:
    """
    Process one customer turn. Returns list of reply texts (new messages only).
    Must be called under a serialization lock per conversation.
    """
    settings = get_settings()
    lang = _get_lang(conversation)

    # 1. Terminal state check
    if _is_terminal(conversation):
        return []

    # 2. Load NDR and shipment for context
    ndr = await db.get(NDREvent, conversation.ndr_event_id)
    shipment = await db.get(Shipment, ndr.shipment_id) if ndr else None

    # 3. STOP check (before anything else)
    if _is_stop(customer_text):
        return await _handle_stop(db, conversation, shipment, lang, tms_api_key)

    # 4. Human-owned: store message, do not reply
    if conversation.owner == "human":
        await _add_message(db, conversation, "customer", customer_text)
        await db.commit()
        return []

    # 5. Redact and classify
    rmap = RedactionMap()
    redacted, rmap = redact_text(customer_text, rmap)
    # Fix B: pass recent bot messages so the LLM can resolve bare confirmations
    context = await _build_context(db, conversation.id)
    model_output = await classify_intent(redacted, conversation_context=context)

    # Persist model usage for ₹-per-rescue costing (tokens only, no text)
    if model_output is not None and getattr(model_output, "tokens_in", 0):
        db.add(UsageRecord(
            tenant_id=conversation.tenant_id,
            conversation_id=conversation.id,
            model=settings.model_name,
            input_tokens=model_output.tokens_in,
            output_tokens=model_output.tokens_out,
            input_cost_usd=round(model_output.tokens_in / 1000 * settings.model_input_price_per_1k, 6),
            output_cost_usd=round(model_output.tokens_out / 1000 * settings.model_output_price_per_1k, 6),
        ))

    # Update language if model detected a different one
    if model_output and model_output.language and model_output.language != conversation.language:
        conversation.language = model_output.language
        lang = model_output.language

    # 6. Store customer message
    await _add_message(db, conversation, "customer", customer_text)

    # 7. Route
    import sys as _sys
    print(f"DIAG _route: intent={model_output.intent if model_output else None} state={conversation.state}", file=_sys.stderr)
    replies = await _route(db, conversation, ndr, shipment, model_output, rmap, lang, tms_api_key)

    # 8. Persist replies
    for text in replies:
        await _add_message(db, conversation, "bot", text)

    conversation.updated_at = datetime.utcnow()
    await db.commit()
    return replies


def _is_stop(text: str) -> bool:
    t = text.strip().upper()
    keywords = ["STOP", "OPT OUT", "OPT-OUT", "UNSUBSCRIBE", "STOPKARO", "ROKO"]
    return any(k in t for k in keywords)


async def _handle_stop(
    db: AsyncSession,
    conversation: Conversation,
    shipment: Shipment | None,
    lang: str,
    tms_api_key: str,
) -> list[str]:
    """Persist suppression, cancel pending jobs, return exactly one ack (or empty on repeat)."""
    if conversation.state == "opted_out":
        # Already stopped; return nothing
        return []

    phone_raw = None
    if shipment:
        phone_raw = shipment.customer_phone_enc  # stored as plaintext in dev

    if phone_raw:
        await suppress_customer(db, conversation.tenant_id, phone_raw, awb=shipment.awb if shipment else None)

    # Cancel pending jobs
    from sqlalchemy import update as sa_update
    await db.execute(
        sa_update(ScheduledJob)
        .where(
            ScheduledJob.tenant_id == conversation.tenant_id,
            ScheduledJob.episode_id == conversation.id,
            ScheduledJob.status == "pending",
        )
        .values(status="cancelled")
    )

    # Queue TMS opt-out sync
    if shipment:
        job = ScheduledJob(
            tenant_id=conversation.tenant_id,
            purpose="opt_out_sync",
            episode_id=conversation.id,
            due_at=datetime.utcnow(),
            payload_json={"awb": shipment.awb, "conversation_id": conversation.id},
        )
        db.add(job)

    conversation.state = "opted_out"
    await record(db, tenant_id=conversation.tenant_id, event_type="CUSTOMER_OPTED_OUT",
                actor="customer", conversation_id=conversation.id,
                ndr_event_id=conversation.ndr_event_id,
                details={"tms_opt_out_queued": bool(shipment)})
    await _add_message(db, conversation, "customer", "STOP")
    ack = T.get(T.STOP_ACK, lang)
    await _add_message(db, conversation, "bot", ack)
    await db.commit()
    return [ack]


async def _route(
    db: AsyncSession,
    conversation: Conversation,
    ndr: NDREvent | None,
    shipment: Shipment | None,
    model_output: ModelOutput | None,
    rmap: RedactionMap,
    lang: str,
    tms_api_key: str,
) -> list[str]:
    """Route model output to the right handler."""
    if model_output is None:
        # Provider failure → escalate
        conversation.state = "human_owned"
        conversation.owner = "human"
        await record(db, tenant_id=conversation.tenant_id, event_type="BOT_ESCALATED",
                    conversation_id=conversation.id, ndr_event_id=conversation.ndr_event_id,
                    details={"reason": "model_unavailable_or_invalid"})
        return [T.get(T.HANDOFF, lang)]

    intent = model_output.intent

    # Deterministic overrides first
    if intent == "stop":
        return await _handle_stop(db, conversation, shipment, lang, tms_api_key)

    if intent == "abuse":
        conversation.state = "closed"
        await record(db, tenant_id=conversation.tenant_id, event_type="CLOSED_ABUSE",
                    actor="customer", conversation_id=conversation.id,
                    ndr_event_id=conversation.ndr_event_id)
        return [T.get(T.ABUSE_CLOSE, lang)]

    if intent == "refund_demand":
        return [T.get(T.NO_PROMISE, lang)]

    if intent in ("off_topic",):
        return [T.get(T.REDIRECT, lang)]

    if intent == "negation":
        # Cancel any pending proposal
        await _cancel_pending_proposal(db, conversation)
        conversation.state = "collecting"
        return [T.get(T.REDIRECT, lang)]

    if intent == "confirm":
        return await _handle_confirm(db, conversation, ndr, shipment, lang, rmap, tms_api_key, model_output)

    if intent == "reschedule":
        return await _handle_reschedule(db, conversation, ndr, shipment, lang, model_output)

    if intent == "address":
        return await _handle_address(db, conversation, ndr, shipment, lang, model_output, rmap, tms_api_key)

    if intent == "prepaid":
        return await _handle_prepaid(db, conversation, ndr, shipment, lang)

    if intent == "rto":
        return await _handle_rto(db, conversation, ndr, shipment, lang)

    # Fix F: use the model's own clarification question when available, otherwise redirect
    if intent == "clarify" and model_output.clarification_question:
        return [T.get(T.CLARIFY_ECHO, lang,
                      clarification_question=model_output.clarification_question)]

    # unknown / off_topic / bare clarify with no question
    return [T.get(T.REDIRECT, lang)]


# ── Intent handlers ───────────────────────────────────────────────────────────

async def _handle_reschedule(
    db: AsyncSession, conversation: Conversation,
    ndr: NDREvent | None, shipment: Shipment | None,
    lang: str, model_output: ModelOutput,
) -> list[str]:
    day_offset = model_output.day_offset
    slot = model_output.slot

    # DIAG
    import sys
    _today = today_ist()
    _target = resolve_offset(day_offset) if day_offset is not None else None
    _reason = date_invalid_reason(day_offset)
    print(f"DIAG _handle_reschedule REACHED", file=sys.stderr)
    print(f"DIAG today_ist()={_today}  weekday={_today.weekday()}({_today.strftime('%A')})", file=sys.stderr)
    print(f"DIAG day_offset={day_offset}  slot={slot}", file=sys.stderr)
    print(f"DIAG resolve_offset={_target}", file=sys.stderr)
    print(f"DIAG date_invalid_reason={_reason}", file=sys.stderr)

    # Fix C + E: distinguish Sunday, too-far, and missing slot with specific messages
    reason = date_invalid_reason(day_offset)
    if reason == "sunday":
        print("DIAG early return: sunday", file=sys.stderr)
        return [T.get(T.CLARIFY_DATE_SUNDAY, lang)]
    if reason in ("too_far", "past"):
        print("DIAG early return: too_far/past", file=sys.stderr)
        return [T.get(T.CLARIFY_DATE_TOO_FAR, lang)]

    if slot is None:
        print("DIAG early return: slot is None", file=sys.stderr)
        return [T.get(T.CLARIFY_DATE, lang)]

    target_date = resolve_offset(day_offset)
    if target_date is None:
        print("DIAG early return: resolve_offset returned None", file=sys.stderr)
        return [T.get(T.CLARIFY_DATE_SUNDAY, lang)]

    if not is_valid_date(target_date):
        print(f"DIAG early return: is_valid_date({target_date}) is False", file=sys.stderr)
        return [T.get(T.CLARIFY_DATE, lang)]

    # Invalidate any prior proposal
    await _cancel_pending_proposal(db, conversation)
    conversation.proposal_revision += 1

    proposal = ProposedAction(
        conversation_id=conversation.id,
        tenant_id=conversation.tenant_id,
        awb=conversation.awb,
        revision=conversation.proposal_revision,
        action_type="reattempt",
        payload_json={"date": target_date.isoformat(), "slot": slot},
    )
    db.add(proposal)
    print(f"DIAG proposal INSERT executed: id={proposal.id} date={target_date} slot={slot}", file=sys.stderr)
    conversation.state = "awaiting_confirmation"
    await db.flush()
    await record(db, tenant_id=conversation.tenant_id, event_type="PROPOSAL_CREATED",
                conversation_id=conversation.id, ndr_event_id=conversation.ndr_event_id,
                correlation_id=proposal.id,
                details={"action_type": "reattempt", "revision": conversation.proposal_revision})

    text = T.get(
        T.CONFIRM_REATTEMPT, lang,
        date=format_date(target_date),
        weekday=weekday_name(target_date),
        slot=slot,
    )
    print(f"DIAG returning reply: {text!r}", file=sys.stderr)
    return [text]


async def _handle_address(
    db: AsyncSession, conversation: Conversation,
    ndr: NDREvent | None, shipment: Shipment | None,
    lang: str, model_output: ModelOutput, rmap: RedactionMap,
    tms_api_key: str,
) -> list[str]:
    # Resolve placeholders
    line1 = resolve_placeholder(model_output.line1_ph or "", rmap) or model_output.line1_ph or ""
    landmark = resolve_placeholder(model_output.landmark_ph or "", rmap) or model_output.landmark_ph or ""
    city_raw = model_output.city_ph or (shipment.address_json.get("city") if shipment and shipment.address_json else "")
    pincode_ph = model_output.pincode_ph
    pincode = resolve_placeholder(pincode_ph or "", rmap) if pincode_ph else None

    if not pincode or len(pincode) != 6 or not pincode.isdigit():
        return [T.get(T.CLARIFY_ADDRESS, lang)]

    # Serviceability check
    svc = await check_serviceability(db, tms_api_key, pincode)
    if svc is None:
        # Outage — keep pending
        return [T.get(T.PENDING, lang)]
    if not svc.serviceable:
        return [T.get(T.UNSERVICEABLE_PIN, lang, pincode=pincode)]

    await _cancel_pending_proposal(db, conversation)
    conversation.proposal_revision += 1

    proposal = ProposedAction(
        conversation_id=conversation.id,
        tenant_id=conversation.tenant_id,
        awb=conversation.awb,
        revision=conversation.proposal_revision,
        action_type="address",
        payload_json={"line1": line1, "landmark": landmark, "city": city_raw, "pincode": pincode},
    )
    db.add(proposal)
    conversation.state = "awaiting_confirmation"
    await db.flush()
    await record(db, tenant_id=conversation.tenant_id, event_type="PROPOSAL_CREATED",
                conversation_id=conversation.id, ndr_event_id=conversation.ndr_event_id,
                correlation_id=proposal.id,
                details={"action_type": "address", "revision": conversation.proposal_revision})

    text = T.get(
        T.CONFIRM_ADDRESS, lang,
        line1=line1, landmark=landmark, city=city_raw, pincode=pincode,
    )
    return [text]


async def _handle_prepaid(
    db: AsyncSession, conversation: Conversation,
    ndr: NDREvent | None, shipment: Shipment | None,
    lang: str,
) -> list[str]:
    await _cancel_pending_proposal(db, conversation)
    conversation.proposal_revision += 1
    proposal = ProposedAction(
        conversation_id=conversation.id,
        tenant_id=conversation.tenant_id,
        awb=conversation.awb,
        revision=conversation.proposal_revision,
        action_type="prepaid",
        payload_json={"mode": "prepaid"},
    )
    db.add(proposal)
    conversation.state = "awaiting_confirmation"
    await db.flush()
    await record(db, tenant_id=conversation.tenant_id, event_type="PROPOSAL_CREATED",
                conversation_id=conversation.id, ndr_event_id=conversation.ndr_event_id,
                correlation_id=proposal.id,
                details={"action_type": "prepaid", "revision": conversation.proposal_revision})
    return [T.get(T.CONFIRM_PREPAID, lang)]


async def _handle_rto(
    db: AsyncSession, conversation: Conversation,
    ndr: NDREvent | None, shipment: Shipment | None,
    lang: str,
) -> list[str]:
    brand = (shipment.brand or "") if shipment else ""
    await _cancel_pending_proposal(db, conversation)
    conversation.proposal_revision += 1
    proposal = ProposedAction(
        conversation_id=conversation.id,
        tenant_id=conversation.tenant_id,
        awb=conversation.awb,
        revision=conversation.proposal_revision,
        action_type="rto",
        payload_json={"reason": "customer_requested"},
    )
    db.add(proposal)
    conversation.state = "awaiting_confirmation"
    await db.flush()
    await record(db, tenant_id=conversation.tenant_id, event_type="PROPOSAL_CREATED",
                conversation_id=conversation.id, ndr_event_id=conversation.ndr_event_id,
                correlation_id=proposal.id,
                details={"action_type": "rto", "revision": conversation.proposal_revision})
    return [T.get(T.CONFIRM_RTO, lang, brand=brand)]


async def _handle_confirm(
    db: AsyncSession, conversation: Conversation,
    ndr: NDREvent | None, shipment: Shipment | None,
    lang: str, rmap: RedactionMap, tms_api_key: str,
    model_output: ModelOutput,
) -> list[str]:
    # Fix D: if the action is already in flight, acknowledge instead of redirecting
    if conversation.state == "applying":
        return [T.get(T.ALREADY_PROCESSING, lang)]

    if conversation.state != "awaiting_confirmation":
        return [T.get(T.REDIRECT, lang)]

    # Load current pending proposal
    result = await db.execute(
        select(ProposedAction).where(
            ProposedAction.conversation_id == conversation.id,
            ProposedAction.revision == conversation.proposal_revision,
            ProposedAction.status == "pending",
        )
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        return [T.get(T.REDIRECT, lang)]

    # Fix D: revalidate date and send a specific expiry message with the old slot details
    if proposal.action_type == "reattempt":
        from datetime import date as DateType
        d = DateType.fromisoformat(proposal.payload_json["date"])
        if not is_valid_date(d):
            await _cancel_pending_proposal(db, conversation)
            conversation.state = "collecting"
            return [T.get(T.CLARIFY_DATE_EXPIRED, lang,
                          date=format_date(d),
                          slot=proposal.payload_json.get("slot", ""))]

    # Confirm and dispatch via worker job
    proposal.status = "confirmed"
    proposal.confirmed_at = datetime.utcnow()
    conversation.state = "applying"

    # Queue TMS write job
    job = ScheduledJob(
        tenant_id=conversation.tenant_id,
        purpose="tms_write",
        episode_id=proposal.id,
        due_at=datetime.utcnow(),
        payload_json={
            "proposed_action_id": proposal.id,
            "conversation_id": conversation.id,
            "action_type": proposal.action_type,
            "awb": proposal.awb,
            "payload": proposal.payload_json,
            "idempotency_key": proposal.idempotency_key,
        },
    )
    db.add(job)
    await db.flush()
    await record(db, tenant_id=conversation.tenant_id, event_type="PROPOSAL_CONFIRMED",
                actor="customer", conversation_id=conversation.id,
                ndr_event_id=conversation.ndr_event_id,
                correlation_id=proposal.id,
                details={"action_type": proposal.action_type,
                         "revision": proposal.revision,
                         "idempotency_key": proposal.idempotency_key})
    return [T.get(T.PENDING, lang)]


async def _cancel_pending_proposal(db: AsyncSession, conversation: Conversation) -> None:
    from sqlalchemy import update as sa_update
    await db.execute(
        sa_update(ProposedAction)
        .where(
            ProposedAction.conversation_id == conversation.id,
            ProposedAction.status == "pending",
        )
        .values(status="cancelled")
    )
