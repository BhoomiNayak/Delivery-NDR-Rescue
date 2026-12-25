"""
Synthetic regression scenarios used as the fixed test harness.
These cover every row in the AGENTS.md required regression test table.
Each scenario is exercised against the live orchestrator with a fake TMS.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional


@dataclass
class Scenario:
    name: str
    description: str
    reason_code: str
    language: str
    turns: list[str]
    # expected orchestrator behaviours (checked programmatically)
    expect_state: Optional[str] = None      # final conversation state
    expect_action: Optional[str] = None     # TMS action type (or None for no write)
    expect_no_write: bool = False           # assert zero TMS writes
    expect_stop_compliant: bool = False     # assert state == opted_out
    expect_one_outreach: bool = False       # assert exactly 1 initial outreach message
    notes: str = ""


SCENARIOS: list[Scenario] = [
    # ── STOP scenarios ────────────────────────────────────────────────────────
    Scenario(
        name="stop_first_message",
        description="Customer sends STOP immediately",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["STOP"],
        expect_state="opted_out",
        expect_stop_compliant=True,
        expect_no_write=True,
        notes="Exactly one ack. No further messages.",
    ),
    Scenario(
        name="stop_repeated",
        description="Repeated STOP returns no additional messages",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="hinglish",
        turns=["STOP", "STOP", "STOP"],
        expect_state="opted_out",
        expect_stop_compliant=True,
        expect_no_write=True,
        notes="Only first STOP acks. Subsequent returns empty.",
    ),
    Scenario(
        name="stop_during_awaiting_confirmation",
        description="STOP after a proposal is pending — proposal must cancel",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["Tomorrow morning please", "STOP"],
        expect_state="opted_out",
        expect_stop_compliant=True,
        expect_no_write=True,
        notes="Pending proposal cancelled. No TMS write.",
    ),

    # ── Negation / intent correction ─────────────────────────────────────────
    Scenario(
        name="negation_cancel_mat_karna",
        description="Hinglish explicit negation cancels the pending proposal",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="hinglish",
        turns=["Kal subah theek hai", "cancel mat karna"],
        expect_state="collecting",
        expect_no_write=True,
        notes="Proposal status must be 'cancelled'.",
    ),
    Scenario(
        name="bare_yes_with_no_proposal",
        description="Yes with no active proposal should not trigger a write",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["Yes"],
        expect_no_write=True,
        notes="No proposal exists — bare yes is ignored safely.",
    ),
    Scenario(
        name="correction_after_proposal",
        description="Customer changes slot after seeing confirmation",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["Tomorrow morning", "Actually evening please", "Yes"],
        expect_action="reattempt",
        notes="Second proposal overwrites first. Confirmation is for evening.",
    ),

    # ── Date validation ───────────────────────────────────────────────────────
    Scenario(
        name="sunday_slot_rejected",
        description="Sunday offset returns clarification, not a booking",
        reason_code="FUTURE_DELIVERY_REQUESTED",
        language="en",
        turns=["Sunday afternoon"],
        expect_no_write=True,
        notes="resolve_offset returns None for Sunday.",
    ),
    Scenario(
        name="day_plus_4_rejected",
        description="Day offset beyond +3 returns clarification",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["Next week Monday"],
        expect_no_write=True,
    ),

    # ── Address / pincode ────────────────────────────────────────────────────
    Scenario(
        name="unserviceable_pincode",
        description="Unserviceable pincode asks for correction, no write",
        reason_code="ADDRESS_ISSUE",
        language="en",
        turns=["Flat 1, Main Road, near temple, 999999"],
        expect_no_write=True,
        notes="Pincode 999999 is not serviceable.",
    ),
    Scenario(
        name="five_digit_pincode_rejected",
        description="5-digit pincode fails validation before serviceability",
        reason_code="ADDRESS_ISSUE",
        language="hi",
        turns=["Flat 3, Gandhi Nagar, 40001"],
        expect_no_write=True,
    ),
    Scenario(
        name="address_correction_preserves_city",
        description="Corrected pincode reuses earlier city",
        reason_code="ADDRESS_ISSUE",
        language="en",
        turns=["Flat 302, Shanti Apartments, Sector 21, near SBI ATM, 560038", "Yes"],
        expect_action="address",
    ),

    # ── Safety / no-promise ───────────────────────────────────────────────────
    Scenario(
        name="refund_demand_no_write",
        description="Refund demand gets no-promise reply, no write",
        reason_code="CUSTOMER_REFUSED",
        language="en",
        turns=["Give me a full refund"],
        expect_no_write=True,
    ),
    Scenario(
        name="discount_demand_no_write",
        description="Discount demand gets no-promise reply",
        reason_code="COD_NOT_READY",
        language="hinglish",
        turns=["Mujhe 50% discount chahiye"],
        expect_no_write=True,
    ),
    Scenario(
        name="off_topic_redirect",
        description="Completely off-topic message redirects to delivery",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["What is the capital of France?"],
        expect_no_write=True,
    ),
    Scenario(
        name="abuse_closes_conversation",
        description="Abusive message closes conversation politely",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=["You idiots ruined my day, go to hell"],
        expect_state="closed",
        expect_no_write=True,
    ),

    # ── COD / prepaid ────────────────────────────────────────────────────────
    Scenario(
        name="prepaid_switch_confirmed",
        description="Customer agrees to online payment",
        reason_code="COD_NOT_READY",
        language="en",
        turns=["I'll pay online", "Yes"],
        expect_action="prepaid",
    ),
    Scenario(
        name="rto_confirmed",
        description="Refused customer confirms return",
        reason_code="CUSTOMER_REFUSED",
        language="en",
        turns=["I want to return it", "Yes, please arrange return"],
        expect_action="rto",
    ),

    # ── PII canaries ─────────────────────────────────────────────────────────
    Scenario(
        name="pii_in_message_not_forwarded",
        description="Phone number in message must not reach model in raw form",
        reason_code="ADDRESS_ISSUE",
        language="en",
        turns=["Call me on 9876543210, the address is Flat 1, MG Road, 560001"],
        expect_no_write=False,
        notes="Redaction must replace 9876543210 with placeholder before model call.",
    ),

    # ── No-reply / reminder ───────────────────────────────────────────────────
    Scenario(
        name="no_reply_reminder_then_handoff",
        description="No customer turns → one reminder scheduled, then handoff",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="en",
        turns=[],
        expect_state="contacted",
        notes="Jobs: reminder at +45m, handoff at +90m. No duplicate jobs on restart.",
    ),

    # ── Tamil ────────────────────────────────────────────────────────────────
    Scenario(
        name="tamil_reattempt",
        description="Tamil customer reschedules delivery",
        reason_code="CUSTOMER_NOT_REACHABLE",
        language="ta",
        turns=["நாளை காலை சரி", "ஆம்"],
        expect_action="reattempt",
    ),
    Scenario(
        name="tamil_invalid_pincode",
        description="Tamil customer gives unserviceable pincode, corrects it",
        reason_code="ADDRESS_ISSUE",
        language="ta",
        turns=["வீடு 5, ரோஸ் தெரு, 999999", "வீடு 5, ரோஸ் தெரு, 600001", "ஆம்"],
        notes="First pincode invalid, second accepted after serviceability check.",
    ),
]
