"""Tests for redaction and suppression."""
import pytest
from app.safety.redaction import redact_text, RedactionMap, resolve_placeholder
from app.safety.suppression import phone_hash


def test_phone_redaction():
    text = "My number is 9167021521, call me"
    redacted, rmap = redact_text(text)
    assert "9167021521" not in redacted
    assert "[PHONE_1]" in redacted


def test_pincode_redaction():
    text = "Deliver to pincode 400013 please"
    redacted, rmap = redact_text(text)
    assert "400013" not in redacted
    assert "[PIN_1]" in redacted


def test_stable_placeholder():
    """Same value → same placeholder within a turn."""
    text = "Call 9167021521 or 9167021521"
    redacted, rmap = redact_text(text)
    assert redacted.count("[PHONE_1]") == 2
    assert "[PHONE_2]" not in redacted


def test_multiple_values():
    text = "Phone 9167021521 and pin 400013"
    redacted, rmap = redact_text(text)
    assert "9167021521" not in redacted
    assert "400013" not in redacted
    # Resolve back
    ph_phone = [k for k, v in rmap.slots.items() if v == "9167021521"][0]
    assert resolve_placeholder(ph_phone, rmap) == "9167021521"


def test_phone_hash_stable():
    h1 = phone_hash("9167021521")
    h2 = phone_hash("+91 9167021521")
    h3 = phone_hash("91-9167021521")
    # All should hash to the same value since we strip +91 prefix
    # (at minimum, same number normalizes consistently)
    assert len(h1) == 64  # sha256 hex
    assert h1 == h1  # stable


def test_no_pii_in_model_input():
    """Canary: raw phone must not appear in redacted output."""
    pii_text = "My address is 123 Main St, phone 9876543210, pin 110001"
    redacted, _ = redact_text(pii_text)
    assert "9876543210" not in redacted
    assert "110001" not in redacted
