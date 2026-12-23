"""
Typed request/response adapters for every TMS write endpoint.
All paths are validated here before they reach the HTTP client.
"""
from __future__ import annotations
from datetime import date as DateType
from typing import Literal
from pydantic import BaseModel, field_validator


# ── Requests ──────────────────────────────────────────────────────────────────

VALID_SLOTS = {"morning", "afternoon", "evening"}


class ReattemptRequest(BaseModel):
    date: str  # YYYY-MM-DD
    slot: Literal["morning", "afternoon", "evening"]
    note: str | None = None

    @field_validator("date")
    @classmethod
    def _validate_date(cls, v: str) -> str:
        DateType.fromisoformat(v)   # raises ValueError on bad format
        return v


class AddressRequest(BaseModel):
    line1: str
    landmark: str
    city: str
    pincode: str

    @field_validator("pincode")
    @classmethod
    def _six_digits(cls, v: str) -> str:
        if not v.isdigit() or len(v) != 6:
            raise ValueError("Pincode must be 6 digits")
        return v


class PaymentModeRequest(BaseModel):
    mode: Literal["prepaid"]


class RtoRequest(BaseModel):
    reason: str


class OptOutRequest(BaseModel):
    pass


# ── Responses ─────────────────────────────────────────────────────────────────

class ReattemptResponse(BaseModel):
    awb: str
    status: str
    next_attempt: dict | None = None


class AddressResponse(BaseModel):
    awb: str
    status: str


class PaymentModeResponse(BaseModel):
    awb: str
    status: str
    payment_link: str | None = None


class RtoResponse(BaseModel):
    awb: str
    status: str


class OptOutResponse(BaseModel):
    awb: str
    opted_out: bool


class PincodeResponse(BaseModel):
    pincode: str
    valid: bool
    serviceable: bool


class ShipmentResponse(BaseModel):
    awb: str
    brand: str | None = None
    status: str
    payment_mode: str | None = None
    cod_amount: float | None = None
    address: dict | None = None
    next_attempt: dict | None = None
    opted_out: bool = False
    timeline: list[dict] = []
