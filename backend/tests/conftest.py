"""
Test configuration. Uses SQLite in-memory for speed; PostgreSQL tests
are tagged @pytest.mark.postgres and run separately.
"""
from __future__ import annotations
import asyncio
import uuid
from datetime import datetime
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.models import Base
from app.models.tenant import Tenant

from app.database import get_db
from app.config import get_settings
from app.api.auth import hash_password


TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def tenant(db: AsyncSession) -> Tenant:
    t = Tenant(
        id=str(uuid.uuid4()),
        name="TestTenant",
        tms_key_encrypted="fake_tms_key",
        created_at=datetime.utcnow(),
    )
    db.add(t)
    await db.commit()
    return t


@pytest_asyncio.fixture
async def app_client(db: AsyncSession, engine):
    """HTTP test client with DB overridden to test session."""
    from app.main import create_app
    import os
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["TMS_API_KEY"] = "fake_tms_key"
    os.environ["ENABLE_EVAL"] = "true"
    os.environ["SECRET_KEY"] = "test_secret_key_32_plus_bytes_xx"

    test_app = create_app()

    async def override_get_db():
        yield db

    test_app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        yield client
