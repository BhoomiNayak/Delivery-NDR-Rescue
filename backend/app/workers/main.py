"""
Standalone worker process.
Runs all background jobs in a continuous loop:
  Every cycle   : TMS writes → opt-out syncs → reconciliation → reminders/handoffs
  Every 2 cycles: NDR polling + outreach creation
"""
import asyncio
import logging
import sys

from ..database import get_session_factory
from ..config import get_settings
from .tms_writer import run_tms_writes
from .reminder import run_reminders
from .opt_out_sync import run_opt_out_syncs
from .polling import run_polling_cycle
from .reconcile import run_reconciliation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

POLL_EVERY_N_CYCLES = 2


async def run_cycle(factory, settings, cycle: int) -> None:
    # 1. TMS writes (highest priority — customers are waiting)
    async with factory() as db:
        try:
            n = await run_tms_writes(db, settings.tms_api_key)
            if n:
                logger.info("TMS writes: %d completed", n)
        except Exception as exc:
            logger.error("tms_writes error: %s", exc)

    # 2. Opt-out syncs (second-highest — STOP must be honoured promptly)
    async with factory() as db:
        try:
            n = await run_opt_out_syncs(db, settings.tms_api_key)
            if n:
                logger.info("Opt-out syncs: %d completed", n)
        except Exception as exc:
            logger.error("opt_out_syncs error: %s", exc)

    # 3. Reconciliation — recover unknown-outcome writes
    async with factory() as db:
        try:
            n = await run_reconciliation(db, settings.tms_api_key)
            if n:
                logger.info("Reconciliation: %d resolved", n)
        except Exception as exc:
            logger.error("reconciliation error: %s", exc)

    # 4. Reminders and handoffs
    async with factory() as db:
        try:
            n = await run_reminders(db)
            if n:
                logger.info("Reminders/handoffs: %d sent", n)
        except Exception as exc:
            logger.error("reminders error: %s", exc)

    # 5. NDR polling (less frequent to stay within rate limits)
    if cycle % POLL_EVERY_N_CYCLES == 0:
        async with factory() as db:
            try:
                n = await run_polling_cycle(db)
                if n:
                    logger.info("Polling: %d new NDRs ingested", n)
            except Exception as exc:
                logger.error("polling error: %s", exc)


async def main() -> None:
    settings = get_settings()
    factory = get_session_factory()
    logger.info(
        "Worker started — interval=%ds tms=%s...",
        settings.worker_poll_interval_seconds,
        settings.tms_api_key[:12] if settings.tms_api_key else "none",
    )
    cycle = 0
    while True:
        try:
            await run_cycle(factory, settings, cycle)
        except Exception as exc:
            logger.error("Unexpected worker cycle error: %s", exc)
        cycle += 1
        await asyncio.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(main())
