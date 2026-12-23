"""Standalone worker process. Runs all background jobs in a loop."""
import asyncio
import logging
import os

from ..database import get_session_factory
from ..config import get_settings
from .ingestion import ingest_ndrs
from .tms_writer import run_tms_writes
from .reminder import run_reminders
from .opt_out_sync import run_opt_out_syncs

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def run_cycle(factory, settings):
    async with factory() as db:
        try:
            await run_tms_writes(db, settings.tms_api_key)
        except Exception as exc:
            logger.error("tms_writes cycle error: %s", exc)

    async with factory() as db:
        try:
            await run_opt_out_syncs(db, settings.tms_api_key)
        except Exception as exc:
            logger.error("opt_out_syncs cycle error: %s", exc)

    async with factory() as db:
        try:
            await run_reminders(db)
        except Exception as exc:
            logger.error("reminders cycle error: %s", exc)


async def main():
    settings = get_settings()
    factory = get_session_factory()
    logger.info("Worker started, poll_interval=%ds", settings.worker_poll_interval_seconds)

    while True:
        await run_cycle(factory, settings)
        await asyncio.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(main())
