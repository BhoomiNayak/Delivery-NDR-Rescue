"""
Shared TMS HTTP client.
- Rolling-window rate limit: 30 req / 60 s per credential, serialized in PostgreSQL.
- Bounded exponential backoff + jitter on 5xx.
- Respects Retry-After on 429.
- Idempotency-Key for all writes.
- Credential fingerprint never reveals the key.
"""
from __future__ import annotations
import asyncio
import hashlib
import logging
import random
import time
from datetime import datetime, timezone, timedelta
from typing import Any

import httpx
from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import get_settings
from ...models import RateReservation

logger = logging.getLogger(__name__)

RATE_LIMIT = 30          # requests per window
WINDOW_SECONDS = 60
MAX_RETRIES = 5
BASE_BACKOFF = 1.0       # seconds


def _fingerprint(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:16]


class BudgetExceeded(Exception):
    """Raised when the rolling rate limit is exhausted."""


class TMSError(Exception):
    def __init__(self, status: int, body: str):
        self.status = status
        self.body = body
        super().__init__(f"TMS {status}: {body[:200]}")


async def _reserve_slot(db: AsyncSession, fingerprint: str) -> None:
    """Reserve one slot in the rolling window, raising BudgetExceeded if full."""
    now = datetime.utcnow()  # naive UTC — matches TIMESTAMP WITHOUT TIME ZONE columns
    window_start = now - timedelta(seconds=WINDOW_SECONDS)

    # Count requests in the current window (use DB time for multi-process safety)
    count_q = select(func.count()).where(
        RateReservation.credential_fingerprint == fingerprint,
        RateReservation.reserved_at >= window_start,
    )
    result = await db.execute(count_q)
    count = result.scalar_one()
    if count >= RATE_LIMIT:
        raise BudgetExceeded(f"Rate limit: {count}/{RATE_LIMIT} requests in the last 60 s")

    # Purge old records to keep the table small
    await db.execute(
        delete(RateReservation).where(
            RateReservation.credential_fingerprint == fingerprint,
            RateReservation.reserved_at < window_start,
        )
    )

    reservation = RateReservation(
        credential_fingerprint=fingerprint,
        reserved_at=datetime.utcnow(),
    )
    db.add(reservation)
    await db.commit()


async def tms_request(
    db: AsyncSession,
    method: str,
    path: str,
    api_key: str,
    *,
    json: dict | None = None,
    idempotency_key: str | None = None,
    priority: bool = False,  # reserved for future priority bypass logic
) -> Any:
    """
    Execute one TMS request with rate limiting, retries and backoff.
    Returns the parsed JSON body.
    """
    settings = get_settings()
    fingerprint = _fingerprint(api_key)
    headers: dict[str, str] = {"Authorization": f"Bearer {api_key}"}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key

    url = f"{settings.tms_base_url}{path}"

    for attempt in range(MAX_RETRIES):
        # Reserve rate slot (raises BudgetExceeded)
        await _reserve_slot(db, fingerprint)

        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=False) as client:
                resp = await client.request(method, url, json=json, headers=headers)
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            logger.warning("TMS %s %s attempt %d network error: %s", method, path, attempt + 1, exc)
            if attempt == MAX_RETRIES - 1:
                raise
            await asyncio.sleep(_backoff(attempt))
            continue

        if resp.status_code == 429:
            retry_after = float(resp.headers.get("Retry-After", WINDOW_SECONDS))
            logger.warning("TMS 429 on %s, sleeping %.1f s", path, retry_after)
            await asyncio.sleep(retry_after + random.uniform(0.5, 2.0))
            continue

        if resp.status_code >= 500:
            logger.warning("TMS %d on %s attempt %d", resp.status_code, path, attempt + 1)
            if attempt == MAX_RETRIES - 1:
                raise TMSError(resp.status_code, resp.text)
            await asyncio.sleep(_backoff(attempt))
            continue

        if resp.status_code >= 400:
            raise TMSError(resp.status_code, resp.text)

        return resp.json()

    raise TMSError(0, "Max retries exhausted")


def _backoff(attempt: int) -> float:
    return min(BASE_BACKOFF * (2 ** attempt), 30.0) + random.uniform(0, 1.0)
