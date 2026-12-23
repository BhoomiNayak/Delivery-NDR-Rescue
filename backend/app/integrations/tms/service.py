"""
High-level TMS service. Wraps the HTTP client with typed operations.
Serviceability results are cached per-pincode for 10 minutes.
"""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from .client import tms_request, TMSError, BudgetExceeded
from .adapters import (
    ReattemptRequest, AddressRequest, PaymentModeRequest,
    RtoRequest, OptOutRequest,
    ReattemptResponse, AddressResponse, PaymentModeResponse,
    RtoResponse, OptOutResponse, PincodeResponse, ShipmentResponse,
)

logger = logging.getLogger(__name__)

# In-memory serviceability cache: pincode -> (serviceable, expires_at)
_pin_cache: dict[str, tuple[bool, datetime]] = {}
_PIN_TTL_SECONDS = 600


async def check_serviceability(
    db: AsyncSession, api_key: str, pincode: str
) -> PincodeResponse | None:
    """Returns None on lookup outage (caller should treat as unknown)."""
    from datetime import datetime
    now = datetime.utcnow()
    if pincode in _pin_cache:
        serviceable, expires = _pin_cache[pincode]
        if now < expires:
            return PincodeResponse(pincode=pincode, valid=True, serviceable=serviceable)
        del _pin_cache[pincode]
    try:
        data = await tms_request(db, "GET", f"/v1/pincodes/{pincode}", api_key)
        result = PincodeResponse(**data)
        from datetime import timedelta
        _pin_cache[pincode] = (result.serviceable, now + timedelta(seconds=_PIN_TTL_SECONDS))
        return result
    except (TMSError, BudgetExceeded, Exception) as exc:
        logger.warning("Serviceability check failed for %s: %s", pincode, exc)
        return None


async def get_shipment(db: AsyncSession, api_key: str, awb: str) -> ShipmentResponse:
    data = await tms_request(db, "GET", f"/v1/shipments/{awb}", api_key)
    return ShipmentResponse(**data)


async def schedule_reattempt(
    db: AsyncSession, api_key: str, awb: str,
    payload: ReattemptRequest, idempotency_key: str,
) -> ReattemptResponse:
    data = await tms_request(
        db, "POST", f"/v1/shipments/{awb}/reattempt", api_key,
        json=payload.model_dump(exclude_none=True),
        idempotency_key=idempotency_key,
    )
    return ReattemptResponse(**data)


async def update_address(
    db: AsyncSession, api_key: str, awb: str,
    payload: AddressRequest, idempotency_key: str,
) -> AddressResponse:
    data = await tms_request(
        db, "POST", f"/v1/shipments/{awb}/address", api_key,
        json=payload.model_dump(),
        idempotency_key=idempotency_key,
    )
    return AddressResponse(**data)


async def switch_to_prepaid(
    db: AsyncSession, api_key: str, awb: str,
    idempotency_key: str,
) -> PaymentModeResponse:
    data = await tms_request(
        db, "POST", f"/v1/shipments/{awb}/payment-mode", api_key,
        json={"mode": "prepaid"},
        idempotency_key=idempotency_key,
    )
    return PaymentModeResponse(**data)


async def initiate_rto(
    db: AsyncSession, api_key: str, awb: str,
    reason: str, idempotency_key: str,
) -> RtoResponse:
    data = await tms_request(
        db, "POST", f"/v1/shipments/{awb}/rto", api_key,
        json={"reason": reason},
        idempotency_key=idempotency_key,
    )
    return RtoResponse(**data)


async def opt_out(
    db: AsyncSession, api_key: str, awb: str, idempotency_key: str,
) -> OptOutResponse:
    data = await tms_request(
        db, "POST", f"/v1/shipments/{awb}/opt-out", api_key,
        json={},
        idempotency_key=idempotency_key,
    )
    return OptOutResponse(**data)


async def get_ndr_page(
    db: AsyncSession, api_key: str, page: int, status: str = "open"
) -> dict:
    return await tms_request(
        db, "GET", f"/v1/ndr?status={status}&page={page}&per_page=50", api_key
    )
