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
    # Should show a confirmation
    assert any("confirm" in r.lower() or "yes" in r.lower() for r in replies)
    # Proposal created
    result = await db.execute(select(ProposedAction).where(ProposedAction.conversation_id == conv.id))
    proposals = result.scalars().all()
    assert len(proposals) == 1
    assert proposals[0].action_type == "reattempt"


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
