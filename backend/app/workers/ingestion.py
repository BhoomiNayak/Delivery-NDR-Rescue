"""
NDR ingestion worker.
- Paginated import with checkpoints.
- Upserts by tenant+NDR ID.
- Deduplication enforced at DB level.
- Never infers closure from absence.
"""
from __future__ import annotations
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Shipment, NDREvent, Tenant, Brand
from ..integrations.tms import get_ndr_page
from ..safety.suppression import phone_hash
from ..services.timeline import record

logger = logging.getLogger(__name__)


async def ingest_ndrs(db: AsyncSession, tenant_id: str, tms_api_key: str) -> dict:
    """
    Import all open NDRs for a tenant, page by page.
    Returns summary: {pages, ndrs_total, new, updated}.
    """
    page = 1
    total_new = 0
    total_updated = 0
    pages_fetched = 0

    while True:
        try:
            data = await get_ndr_page(db, tms_api_key, page, "open")
        except Exception as exc:
            logger.error("NDR page %d fetch failed: %s", page, exc)
            break

        events = data.get("data") or []
        for event in events:
            is_new = await _upsert_event(db, tenant_id, event)
            if is_new:
                total_new += 1
            else:
                total_updated += 1

        await db.commit()
        pages_fetched += 1

        next_page = data.get("next_page")
        if not next_page:
            break
        page = next_page

    logger.info(
        "Ingestion done tenant=%s pages=%d new=%d updated=%d",
        tenant_id, pages_fetched, total_new, total_updated,
    )
    return {"pages": pages_fetched, "new": total_new, "updated": total_updated}


async def _upsert_event(db: AsyncSession, tenant_id: str, event: dict) -> bool:
    """Returns True if newly created, False if updated."""
    ndr_id = event["ndr_id"]
    awb = event["awb"]

    # Upsert shipment
    result = await db.execute(
        select(Shipment).where(Shipment.tenant_id == tenant_id, Shipment.awb == awb)
    )
    ship = result.scalar_one_or_none()

    cust = event.get("customer") or {}
    addr = event.get("address") or {}
    items = event.get("items") or []

    if ship is None:
        ship = Shipment(
            tenant_id=tenant_id,
            awb=awb,
            brand=event.get("brand"),
            status="NDR",
            payment_mode=event.get("payment_mode"),
            cod_amount=event.get("cod_amount"),
            address_json=addr,
            customer_name_enc=cust.get("name"),
            customer_phone_enc=cust.get("phone"),
            customer_phone_hash=phone_hash(cust.get("phone") or "") if cust.get("phone") else None,
            preferred_language=cust.get("preferred_language"),
            items_json=items,
        )
        db.add(ship)
        await db.flush()
    else:
        # Update mutable fields but keep existing history
        ship.brand = event.get("brand") or ship.brand
        ship.status = event.get("status", ship.status)
        ship.tms_updated_at = datetime.utcnow()

    # Upsert NDR event
    result = await db.execute(
        select(NDREvent).where(NDREvent.tenant_id == tenant_id, NDREvent.ndr_id == ndr_id)
    )
    ndr = result.scalar_one_or_none()

    if ndr is None:
        attempted_at = None
        if event.get("attempted_at"):
            try:
                dt = datetime.fromisoformat(event["attempted_at"].replace("Z", "+00:00"))
                # Strip timezone to match TIMESTAMP WITHOUT TIME ZONE columns
                attempted_at = dt.replace(tzinfo=None)
            except (ValueError, AttributeError):
                pass

        ndr = NDREvent(
            tenant_id=tenant_id,
            shipment_id=ship.id,
            ndr_id=ndr_id,
            awb=awb,
            reason_code=event.get("reason_code", ""),
            courier_remark=event.get("courier_remark"),
            attempt_no=event.get("attempt_no", 1),
            attempted_at=attempted_at,
            brand=event.get("brand"),
        )
        db.add(ndr)
        await _ensure_brand(db, tenant_id, event.get("brand"))
        await record(db, tenant_id=tenant_id, event_type="NDR_INGESTED",
                     correlation_id=ndr_id,
                     details={"reason_code": event.get("reason_code"),
                              "attempt_no": event.get("attempt_no", 1)})
        return True

    await _ensure_brand(db, tenant_id, event.get("brand"))
    return False


async def _ensure_brand(db, tenant_id: str, name: str | None) -> None:
    """Seed a Brand row per distinct brand name so ops can configure policy."""
    if not name:
        return
    result = await db.execute(
        select(Brand).where(Brand.tenant_id == tenant_id, Brand.name == name)
    )
    if not result.scalar_one_or_none():
        db.add(Brand(tenant_id=tenant_id, name=name))
