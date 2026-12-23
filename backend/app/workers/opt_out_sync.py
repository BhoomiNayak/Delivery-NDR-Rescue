"""
Sync TMS opt-outs for STOP'd customers.
Runs even if TMS is temporarily unavailable — retried on next cycle.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import ScheduledJob, OptOut
from ..integrations.tms import opt_out as tms_opt_out
from ..integrations.tms.client import TMSError, BudgetExceeded

logger = logging.getLogger(__name__)


async def run_opt_out_syncs(db: AsyncSession, tms_api_key: str) -> int:
    now = datetime.utcnow()
    lease_until = now + timedelta(seconds=120)

    result = await db.execute(
        select(ScheduledJob).where(
            ScheduledJob.purpose == "opt_out_sync",
            ScheduledJob.status == "pending",
            ScheduledJob.due_at <= now,
        ).limit(10).with_for_update(skip_locked=True)
    )
    jobs = result.scalars().all()

    count = 0
    for job in jobs:
        job.status = "running"
        job.attempts += 1
        job.lease_until = lease_until
        await db.commit()

        try:
            p = job.payload_json or {}
            awb = p.get("awb")
            if awb:
                idem_key = f"optout-{awb}-{job.id}"
                await tms_opt_out(db, tms_api_key, awb, idem_key)
            job.status = "done"
            job.completed_at = datetime.utcnow()
            count += 1
        except BudgetExceeded:
            job.status = "pending"
            job.due_at = datetime.utcnow() + timedelta(seconds=65)
        except TMSError as exc:
            if exc.status == 404:
                job.status = "done"  # AWB not found — no-op
                count += 1
            else:
                job.status = "pending"
                job.due_at = datetime.utcnow() + timedelta(seconds=30)
        except Exception as exc:
            logger.error("opt_out_sync job %s failed: %s", job.id, exc)
            job.status = "failed"
        await db.commit()

    return count
