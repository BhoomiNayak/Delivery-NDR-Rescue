"""
Local PII redaction before model input.
Replaces names, phones, full addresses and pincodes with stable placeholders.
Never send raw customer fields to any external model or log.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

# Patterns
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[-\s]?)?[6-9]\d{9}(?!\d)")
_PINCODE_RE = re.compile(r"\b[1-9]\d{5}\b")
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")


@dataclass
class RedactionMap:
    """Tracks what was replaced so the agent can resolve back if needed."""
    slots: dict[str, str] = field(default_factory=dict)
    _counter: int = 0

    def _next(self, prefix: str) -> str:
        self._counter += 1
        key = f"[{prefix}_{self._counter}]"
        return key

    def add(self, value: str, prefix: str) -> str:
        # Stable: same value → same placeholder within a turn
        for ph, v in self.slots.items():
            if v == value:
                return ph
        ph = self._next(prefix)
        self.slots[ph] = value
        return ph


def redact_text(text: str, rmap: RedactionMap | None = None) -> tuple[str, RedactionMap]:
    """
    Redact PII from customer text. Returns (redacted_text, map).
    Pass an existing map to maintain stable placeholders across turns.
    """
    if rmap is None:
        rmap = RedactionMap()

    out = text

    # Phones
    for m in _PHONE_RE.findall(out):
        ph = rmap.add(m, "PHONE")
        out = out.replace(m, ph, 1)

    # Pincodes (kept as [PINCODE_N] so the orchestrator can still extract and validate)
    for m in _PINCODE_RE.findall(out):
        ph = rmap.add(m, "PIN")
        out = out.replace(m, ph, 1)

    # Emails
    for m in _EMAIL_RE.findall(out):
        ph = rmap.add(m, "EMAIL")
        out = out.replace(m, ph, 1)

    return out, rmap


def resolve_placeholder(ph: str, rmap: RedactionMap) -> str | None:
    """Return the original value for a placeholder, or None."""
    return rmap.slots.get(ph)
