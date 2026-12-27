"""Independent regression cases for local routing and confirmation safety."""
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.agent.local import explicit, opt_out, positive
from app.agent.orchestrator import process_turn
from app.models import ProposedAction, ScheduledJob
from tests.test_orchestrator import _make_conversation


@pytest.mark.parametrize("text", ["Stop texting me", "unsubscribe!", "please STOP", "opt out"])
def test_suppression(text):
    assert opt_out(text)


@pytest.mark.parametrize("text", ["Stop wasting time", "don't stop", "bus stop near the park", "nonstop"])
def test_unrelated_stop(text):
    assert not opt_out(text)


@pytest.mark.parametrize("text", ["yes but tomorrow", "no", "haan lekin nahi", "yes?", "no problem"])
def test_not_unconditional_consent(text):
    assert not positive(text)


@pytest.mark.parametrize("text", ["tomorrow morning or evening", "not tomorrow morning",
                                  "today or tomorrow afternoon", "kal shaam nahi"])
def test_ambiguous_request(text):
    assert explicit(text, "en").slot is None


@pytest.mark.asyncio
async def test_private_address_and_correction(db):
    conv, _, _, _ = await _make_conversation(db)
    check = AsyncMock(return_value=SimpleNamespace(serviceable=True))
    with patch("app.agent.orchestrator.check_serviceability", check), patch(
            "app.agent.orchestrator.classify_intent", side_effect=AssertionError("PII sent to model")):
        await process_turn(db, conv, "Flat 42, River Lane, near Central Library, 12345", "dummy")
        assert conv.state != "awaiting_confirmation"
        check.assert_not_awaited()
        await process_turn(db, conv, "Correct PIN 400014 please", "dummy")
        assert conv.state == "awaiting_confirmation"
        item = await db.scalar(select(ProposedAction).where(ProposedAction.conversation_id == conv.id))
        assert item.payload_json == dict(line1="Flat 42, River Lane", landmark="Central Library",
                                         city="Mumbai", pincode="400014")
        assert not await db.scalar(select(ScheduledJob).where(ScheduledJob.tenant_id == conv.tenant_id))


@pytest.mark.asyncio
async def test_correction_invalidates_return(db):
    conv, _, _, _ = await _make_conversation(db)
    await process_turn(db, conv, "Please return my parcel", "dummy")
    assert conv.state == "awaiting_confirmation"
    await process_turn(db, conv, "Don't cancel it", "dummy")
    await process_turn(db, conv, "yes", "dummy")
    assert not await db.scalar(select(ScheduledJob).where(ScheduledJob.tenant_id == conv.tenant_id))


@pytest.mark.asyncio
async def test_unserviceable_pin_never_proposed(db):
    conv, _, _, _ = await _make_conversation(db)
    with patch("app.agent.orchestrator.check_serviceability", new=AsyncMock(
            return_value=SimpleNamespace(serviceable=False))):
        await process_turn(db, conv, "House 7, Oak Lane, near school, 411010", "fake")
        assert not await db.scalar(select(ProposedAction).where(ProposedAction.conversation_id == conv.id))
