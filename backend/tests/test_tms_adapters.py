"""Tests for TMS request/response adapters."""
import pytest
from pydantic import ValidationError
from app.integrations.tms.adapters import (
    ReattemptRequest, AddressRequest, PaymentModeRequest, RtoRequest,
)


def test_reattempt_valid():
    r = ReattemptRequest(date="2024-03-05", slot="morning")
    assert r.date == "2024-03-05"
    assert r.slot == "morning"


def test_reattempt_invalid_date():
    with pytest.raises(ValidationError):
        ReattemptRequest(date="not-a-date", slot="morning")


def test_reattempt_invalid_slot():
    with pytest.raises(ValidationError):
        ReattemptRequest(date="2024-03-05", slot="midnight")


def test_address_valid():
    a = AddressRequest(line1="Flat 1", landmark="Near SBI ATM", city="Mumbai", pincode="400013")
    assert a.pincode == "400013"


def test_address_invalid_pincode_short():
    with pytest.raises(ValidationError):
        AddressRequest(line1="x", landmark="y", city="z", pincode="40013")


def test_address_invalid_pincode_letters():
    with pytest.raises(ValidationError):
        AddressRequest(line1="x", landmark="y", city="z", pincode="4000AB")


def test_payment_mode():
    p = PaymentModeRequest(mode="prepaid")
    assert p.mode == "prepaid"


def test_payment_mode_invalid():
    with pytest.raises(ValidationError):
        PaymentModeRequest(mode="cod")
