"""
Rate limiter tests: at-most 30 req/min per key.
"""
from __future__ import annotations
import asyncio
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.models import Base
from app.integrations.tms.client import _reserve_slot, BudgetExceeded, _fingerprint
from app.models.job import RateReservation

TEST_DB = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="module")
async def engine():
    eng = create_async_engine(TEST_DB, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine) -> AsyncSession:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest.mark.asyncio
async def test_rate_limit_allows_30(db):
    fp = _fingerprint("test_key_allow")
    # Reserve 30 slots — all should succeed
    for _ in range(30):
        await _reserve_slot(db, fp)
        await db.commit()


@pytest.mark.asyncio
async def test_rate_limit_blocks_31st(db):
    fp = _fingerprint("test_key_block")
    for _ in range(30):
        await _reserve_slot(db, fp)
        await db.commit()
    with pytest.raises(BudgetExceeded):
        await _reserve_slot(db, fp)


@pytest.mark.asyncio
async def test_rate_limit_different_keys_independent(db):
    fp1 = _fingerprint("key_a")
    fp2 = _fingerprint("key_b")
    for _ in range(30):
        await _reserve_slot(db, fp1)
        await db.commit()
    # fp2 should still have full budget
    for _ in range(5):
        await _reserve_slot(db, fp2)
        await db.commit()
