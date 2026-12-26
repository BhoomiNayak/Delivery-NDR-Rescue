"""
Append-only timeline recorder.
Callers pass only non-PII details (enums, ids, counts, offsets).
Never commits — the caller's transaction commits atomically with the state change.
"""
from __future__ import annotations
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import TimelineEvent


async def record(
    db: AsyncSession,
    *,
    tenant_id: str,
    event_type: str,
    actor: str = "system",
    ndr_event_id: str | None = None,
    conversation_id: str | None = None,
    correlation_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(TimelineEvent(
        tenant_id=tenant_id,
        ndr_event_id=ndr_event_id,
        conversation_id=conversation_id,
        actor=actor,
        event_type=event_type,
        correlation_id=correlation_id,
        details_json=details or {},
        occurred_at=datetime.utcnow(),
    ))
