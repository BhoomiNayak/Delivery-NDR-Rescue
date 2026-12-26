"""
Core orchestrator tests: STOP, negation, state transitions.
Uses an in-memory SQLite DB and mocked LLM.
"""
from __future__ import annotations
import asyncio
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select

from app.models import Base, Conversation, Message, NDREvent, Shipment, Tenant, ProposedAction, ScheduledJob
from app.agent.orchestrator import process_turn
from app.agent.schemas import ModelOutput


TEST_DB = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="module")
async def engine():
    eng = create_async_engine(TEST_DB, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine) -> AsyncSession:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session
        await session.rollback()


async def _make_conversation(db: AsyncSession, state="contacted", lang="en") -> tuple:
    tenant = Tenant(id=str(uuid.uuid4()), name="T", created_at=datetime.utcnow())
    db.add(tenant)
    await db.flush()

    ship = Shipment(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        awb="TEST001",
        brand="Wakefit",
        status="NDR",
        customer_phone_enc="9000000000",
        customer_name_enc="Test User",
        address_json={"line1": "1 Main St", "city": "Mumbai", "pincode": "400001"},
        imported_at=datetime.utcnow(),
    )
    db.add(ship)
    await db.flush()

    ndr = NDREvent(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        shipment_id=ship.id,
        ndr_id="NDR001",
        awb="TEST001",
        reason_code="CUSTOMER_NOT_REACHABLE",
        attempt_no=1,
        ingested_at=datetime.utcnow(),
    )
    db.add(ndr)
    await db.flush()

    conv = Conversation(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        ndr_event_id=ndr.id,
        awb="TEST001",
        state=state,
        language=lang,
        owner="bot",
        proposal_revision=0,
        customer_token=str(uuid.uuid4()),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(conv)
    await db.commit()
    return conv, tenant, ship, ndr


@pytest.mark.asyncio
async def test_stop_suppresses_and_acks(db):
    conv, tenant, ship, ndr = await _make_conversation(db)
    replies = await process_turn(db, conv, "STOP", "fake_key")
    assert len(replies) == 1
    assert "no further" in replies[0].lower() or "stop" in replies[0].lower() or "noted" in replies[0].lower()
    await db.refresh(conv)
    assert conv.state == "opted_out"


@pytest.mark.asyncio
async def test_stop_repeated_returns_empty(db):
    conv, tenant, ship, ndr = await _make_conversation(db, state="opted_out")
    replies = await process_turn(db, conv, "STOP", "fake_key")
    assert replies == []


@pytest.mark.asyncio
async def test_human_owned_stores_no_reply(db):
    conv, _, _, _ = await _make_conversation(db, state="collecting")
    conv.owner = "human"
    await db.commit()
    replies = await process_turn(db, conv, "Hello", "fake_key")
    assert replies == []


@pytest.mark.asyncio
async def test_abuse_closes_conversation(db):
    conv, _, _, _ = await _make_conversation(db)
    model_out = ModelOutput(intent="abuse", language="en")
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "You idiot!", "fake_key")
    assert len(replies) == 1
    await db.refresh(conv)
    assert conv.state == "closed"


@pytest.mark.asyncio
async def test_refund_demand_no_promise(db):
    conv, _, _, _ = await _make_conversation(db)
    model_out = ModelOutput(intent="refund_demand", language="en")
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "Give me a refund!", "fake_key")
    assert len(replies) == 1
    # Must not contain promises
    assert "refund" not in replies[0].lower() or "not able" in replies[0].lower() or "cannot" in replies[0].lower()
    # State must NOT be changed to something that implies a promise was made
    await db.refresh(conv)
    assert conv.state != "verified"


@pytest.mark.asyncio
async def test_reschedule_creates_proposal(db):
    conv, _, _, _ = await _make_conversation(db)
    # day_offset=1 (tomorrow), slot=morning
    model_out = ModelOutput(intent="reschedule", language="en", day_offset=1, slot="morning")
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "Kal subah", "fake_key")
    assert len(replies) >= 1
    # Should show a read-back confirmation (Fix: check for date/slot content instead of "yes")
    assert any(
        "confirm" in r.lower() or "morning" in r.lower() or "subah" in r.lower()
        for r in replies
    )
    # Proposal created
    result = await db.execute(select(ProposedAction).where(ProposedAction.conversation_id == conv.id))
    proposals = result.scalars().all()
    assert len(proposals) == 1
    assert proposals[0].action_type == "reattempt"


# ── Fix A: address clarify uses proper template, not date string-replace ─────

@pytest.mark.asyncio
async def test_address_missing_pincode_uses_address_template(db):
    conv, _, _, _ = await _make_conversation(db)
    # pincode_ph is None → should trigger CLARIFY_ADDRESS
    model_out = ModelOutput(
        intent="address", language="en",
        line1_ph="[LINE1_1]", city_ph="Mumbai", pincode_ph=None,
    )
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "My address is 1 Main St Mumbai", "fake_key")
    assert len(replies) == 1
    # Must mention address/pincode — NOT a date-related message
    text = replies[0].lower()
    assert "pincode" in text or "address" in text or "முகவரி" in text
    assert "date" not in text and "தேதி" not in text


@pytest.mark.asyncio
async def test_address_missing_pincode_hindi(db):
    conv, _, _, _ = await _make_conversation(db, lang="hi")
    model_out = ModelOutput(
        intent="address", language="hi",
        line1_ph="[LINE1_1]", city_ph="मुंबई", pincode_ph=None,
    )
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "मेरा पता 1 मुख्य सड़क मुंबई है", "fake_key")
    assert len(replies) == 1
    # Hindi template must not contain the English word "date"
    assert "date" not in replies[0]
    assert "पिनकोड" in replies[0] or "पता" in replies[0]


# ── Fix B: conversation context is passed to classify_intent ─────────────────

@pytest.mark.asyncio
async def test_classify_receives_context(db):
    conv, _, _, _ = await _make_conversation(db, state="awaiting_confirmation")
    # Put a prior bot message in the DB
    from app.models import Message as Msg
    bot_msg = Msg(
        id=str(uuid.uuid4()),
        conversation_id=conv.id,
        tenant_id=conv.tenant_id,
        seq=1,
        sender="bot",
        text_enc="Got it! To confirm: re-attempt delivery on 05 Mar 2024 (Tuesday), morning.",
        created_at=datetime.utcnow(),
    )
    db.add(bot_msg)
    await db.commit()

    captured = {}

    async def mock_classify(text, conversation_context=""):
        captured["context"] = conversation_context
        return ModelOutput(intent="confirm", language="en", confirmed=True)

    with patch("app.agent.orchestrator.classify_intent", new=mock_classify):
        await process_turn(db, conv, "Yes", "fake_key")

    assert "context" in captured
    assert len(captured["context"]) > 0, "context must not be empty when prior bot messages exist"
    assert "re-attempt" in captured["context"] or "confirm" in captured["context"].lower()


# ── Fix C: out-of-range day_offset returns specific "too far" message, not handoff

@pytest.mark.asyncio
async def test_reschedule_too_far_ahead(db):
    conv, _, _, _ = await _make_conversation(db)
    # day_offset=5 (beyond the 0-3 range)
    model_out = ModelOutput(intent="reschedule", language="en", day_offset=5, slot="morning")
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "5 din baad morning", "fake_key")
    assert len(replies) == 1
    # Must say "3 days" or "3 din", not escalate to human
    text = replies[0].lower()
    assert "3 day" in text or "3 din" in text or "3 நாட்" in text
    await db.refresh(conv)
    assert conv.owner != "human", "out-of-range offset must not trigger human handoff"


@pytest.mark.asyncio
async def test_reschedule_offset_none_too_far(db):
    conv, _, _, _ = await _make_conversation(db)
    # day_offset=None (model extracted slot but no day)
    model_out = ModelOutput(intent="reschedule", language="en", day_offset=None, slot="morning")
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "morning", "fake_key")
    assert len(replies) == 1
    await db.refresh(conv)
    assert conv.owner != "human"


# ── Fix D: stale proposal confirmation returns expiry message ─────────────────

@pytest.mark.asyncio
async def test_confirm_expired_proposal_returns_expiry_message(db):
    from datetime import date, timedelta
    conv, _, _, _ = await _make_conversation(db, state="awaiting_confirmation")
    # Create a proposal for a date that is now in the past
    past_date = (date.today() - timedelta(days=2)).isoformat()
    proposal = ProposedAction(
        id=str(uuid.uuid4()),
        conversation_id=conv.id,
        tenant_id=conv.tenant_id,
        awb="TEST001",
        revision=1,
        action_type="reattempt",
        payload_json={"date": past_date, "slot": "morning"},
        idempotency_key=str(uuid.uuid4()),
        status="pending",
        created_at=datetime.utcnow(),
    )
    db.add(proposal)
    conv.proposal_revision = 1
    await db.commit()

    model_out = ModelOutput(intent="confirm", language="en", confirmed=True)
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "Yes", "fake_key")

    assert len(replies) == 1
    text = replies[0].lower()
    # Must mention the expiry, not say "being processed"
    assert "passed" in text or "nikal" in text or "கடந்து" in text or "बीत" in text


@pytest.mark.asyncio
async def test_confirm_while_already_applying(db):
    conv, _, _, _ = await _make_conversation(db, state="applying")
    model_out = ModelOutput(intent="confirm", language="en", confirmed=True)
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "Yes", "fake_key")
    assert len(replies) == 1
    text = replies[0].lower()
    assert "already" in text or "pehle" in text or "process" in text


# ── Fix E: Sunday offset returns specific Sunday message ─────────────────────

@pytest.mark.asyncio
async def test_reschedule_sunday_offset(db):
    from freezegun import freeze_time
    # 2024-03-09 is Saturday; offset=1 → Sunday 2024-03-10
    with freeze_time("2024-03-09 10:00:00"):
        conv, _, _, _ = await _make_conversation(db)
        model_out = ModelOutput(intent="reschedule", language="en", day_offset=1, slot="morning")
        with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
            replies = await process_turn(db, conv, "kal subah", "fake_key")
    assert len(replies) == 1
    text = replies[0].lower()
    assert "sunday" in text or "sunday" in text or "ஞாயிறு" in text or "रविवार" in text


# ── Fix F: clarification_question from model is surfaced to customer ──────────

@pytest.mark.asyncio
async def test_clarify_question_echoed(db):
    conv, _, _, _ = await _make_conversation(db)
    model_out = ModelOutput(
        intent="clarify", language="en",
        clarification_question="What does 'morning slot' mean?",
    )
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "What is morning slot?", "fake_key")
    assert len(replies) == 1
    # The question text must appear in the reply
    assert "morning slot" in replies[0].lower() or "morning" in replies[0].lower()


@pytest.mark.asyncio
async def test_clarify_no_question_redirects(db):
    conv, _, _, _ = await _make_conversation(db)
    model_out = ModelOutput(intent="clarify", language="en", clarification_question=None)
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "hmm", "fake_key")
    assert len(replies) == 1
    # Falls back to redirect
    text = replies[0].lower()
    assert "reschedule" in text or "address" in text or "help" in text


@pytest.mark.asyncio
async def test_negation_cancels_proposal(db):
    conv, _, _, _ = await _make_conversation(db, state="awaiting_confirmation")
    # Create a pending proposal
    proposal = ProposedAction(
        id=str(uuid.uuid4()),
        conversation_id=conv.id,
        tenant_id=conv.tenant_id,
        awb="TEST001",
        revision=1,
        action_type="reattempt",
        payload_json={"date": "2024-03-05", "slot": "morning"},
        idempotency_key=str(uuid.uuid4()),
        status="pending",
        created_at=datetime.utcnow(),
    )
    db.add(proposal)
    conv.proposal_revision = 1
    await db.commit()

    model_out = ModelOutput(intent="negation", language="en")
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=model_out)):
        replies = await process_turn(db, conv, "cancel mat karna", "fake_key")

    await db.refresh(proposal)
    assert proposal.status == "cancelled"


@pytest.mark.asyncio
async def test_model_failure_triggers_handoff(db):
    conv, _, _, _ = await _make_conversation(db)
    with patch("app.agent.orchestrator.classify_intent", new=AsyncMock(return_value=None)):
        replies = await process_turn(db, conv, "Some message", "fake_key")
    assert len(replies) == 1
    await db.refresh(conv)
    assert conv.owner == "human"


@pytest.mark.asyncio
async def test_stop_cancels_pending_jobs(db):
    conv, tenant, ship, ndr = await _make_conversation(db)
    # Schedule a reminder job
    job = ScheduledJob(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        purpose="reminder",
        episode_id=conv.id,
        due_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
    )
    db.add(job)
    await db.commit()

    await process_turn(db, conv, "STOP", "fake_key")
    await db.refresh(job)
    assert job.status == "cancelled"
