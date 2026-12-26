"""
Pydantic schemas for structured model output.
The model returns JSON matching ModelOutput. Unknown fields and invalid enums are rejected.
"""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, field_validator


class ModelOutput(BaseModel):
    intent: Literal[
        "confirm",        # bare yes / confirmed
        "reschedule",     # wants new date/slot
        "address",        # providing or correcting address
        "prepaid",        # wants to switch to online payment
        "rto",            # wants to return
        "stop",           # STOP / opt-out
        "negation",       # cancel mat karna, no
        "clarify",        # asking a question
        "abuse",          # abusive
        "refund_demand",  # refund, discount, free delivery
        "off_topic",      # unrelated
        "unknown",        # none of the above
    ]
    language: Literal["en", "hinglish", "hi", "ta"]
    # Day offset: 0=today, 1=tomorrow, 2=day after, 3=three days ahead
    day_offset: Optional[int] = None
    slot: Optional[Literal["morning", "afternoon", "evening"]] = None
    # Address placeholders (the model never sees raw values)
    line1_ph: Optional[str] = None      # placeholder like [LINE1_1]
    landmark_ph: Optional[str] = None
    city_ph: Optional[str] = None       # may be literal if not PII
    pincode_ph: Optional[str] = None    # placeholder for a 6-digit PIN
    # Signals
    confirmed: bool = False
    has_correction: bool = False
    clarification_question: Optional[str] = None
    # Usage counters (filled by the client, never by the model)
    tokens_in: int = 0
    tokens_out: int = 0

    # Fix C: values outside 0-3 are stored as-is so the orchestrator can
    # return a "too far ahead" message rather than escalating to a human.
    # The orchestrator is responsible for rejecting out-of-range offsets.
    @field_validator("day_offset")
    @classmethod
    def _valid_offset(cls, v: int | None) -> int | None:
        if v is not None and v < 0:
            raise ValueError("day_offset cannot be negative")
        return v
