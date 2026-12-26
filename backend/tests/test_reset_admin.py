"""Tests for scripts/reset_admin.py

Each database test spins up its own isolated in-memory SQLite engine so
there is exactly one admin row present — matching what the script assumes
(it updates the oldest admin).  Verifies:

- Happy path: email and password are updated, account stays active.
- Resetting with the same email leaves email unchanged but updates the hash.
- Tenant rows are not touched.
- Script exits non-zero when no admin exists.
- _prompt_credentials() reads from environment variables.
- Validation rejects passwords shorter than 8 characters.
- Validation rejects an empty / whitespace-only email.
- Validation raises when interactive confirmation does not match.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import patch

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.auth import hash_password, verify_password
from app.models.base import Base
from app.models.tenant import Tenant, User


# ---------------------------------------------------------------------------
# Per-test isolated engine fixture
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def fresh_db() -> AsyncSession:
    """One in-memory SQLite DB per test, torn down afterwards."""
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(eng, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session

    await eng.dispose()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _seed(db: AsyncSession, email: str = "admin@example.com") -> tuple[Tenant, User]:
    tenant = Tenant(
        id=str(uuid.uuid4()),
        name="TestTenant",
        tms_key_encrypted="fake",
        created_at=datetime.utcnow(),
    )
    db.add(tenant)
    await db.flush()

    user = User(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        email=email,
        hashed_password=hash_password("originalpass1"),
        role="admin",
        is_active=True,
        created_at=datetime.utcnow(),
    )
    db.add(user)
    await db.commit()
    return tenant, user


def _make_factory(db: AsyncSession):
    """Synchronous callable that returns an async context manager over `db`.

    get_session_factory() returns a plain callable (async_sessionmaker).
    Calling it returns an async context manager — no await at the call site.
    """
    class _FakeSession:
        async def __aenter__(self):
            return db
        async def __aexit__(self, *_):
            pass

    def _factory():
        return _FakeSession()

    return _factory


async def _run_reset(db: AsyncSession, email: str, password: str) -> None:
    import scripts.reset_admin as module
    with patch.object(module, "get_session_factory", return_value=_make_factory(db)):
        await module._reset(email, password)


async def _reload_user(db: AsyncSession, user_id: str) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_reset_updates_email_and_password(fresh_db: AsyncSession):
    _, admin = await _seed(fresh_db, "before@example.com")

    await _run_reset(fresh_db, "after@example.com", "newpassword123")

    fresh = await _reload_user(fresh_db, admin.id)
    assert fresh.email == "after@example.com"
    assert verify_password("newpassword123", fresh.hashed_password)
    assert fresh.is_active is True
    assert fresh.role == "admin"


@pytest.mark.asyncio
async def test_reset_keeps_same_email(fresh_db: AsyncSession):
    _, admin = await _seed(fresh_db, "same@example.com")

    await _run_reset(fresh_db, "same@example.com", "brandnewpass99")

    fresh = await _reload_user(fresh_db, admin.id)
    assert fresh.email == "same@example.com"
    assert verify_password("brandnewpass99", fresh.hashed_password)


@pytest.mark.asyncio
async def test_reset_does_not_affect_tenant(fresh_db: AsyncSession):
    tenant, _ = await _seed(fresh_db)
    original_name = tenant.name

    await _run_reset(fresh_db, "x@example.com", "xpassword1")

    result = await fresh_db.execute(select(Tenant).where(Tenant.id == tenant.id))
    assert result.scalar_one().name == original_name


@pytest.mark.asyncio
async def test_no_admin_exits_nonzero(fresh_db: AsyncSession):
    """Empty database — no admin row — must cause sys.exit(1)."""
    import scripts.reset_admin as module
    with patch.object(module, "get_session_factory", return_value=_make_factory(fresh_db)):
        with pytest.raises(SystemExit) as exc_info:
            await module._reset("nobody@example.com", "irrelevant")
    assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# Credential prompt / validation (no DB needed)
# ---------------------------------------------------------------------------

def test_prompt_credentials_from_env(monkeypatch):
    monkeypatch.setenv("NEW_ADMIN_EMAIL", "env@example.com")
    monkeypatch.setenv("NEW_ADMIN_PASSWORD", "envpassword1")

    import scripts.reset_admin as module
    email, password = module._prompt_credentials()

    assert email == "env@example.com"
    assert password == "envpassword1"


def test_prompt_rejects_short_password(monkeypatch):
    monkeypatch.setenv("NEW_ADMIN_EMAIL", "a@b.com")
    monkeypatch.setenv("NEW_ADMIN_PASSWORD", "short")

    import scripts.reset_admin as module
    with pytest.raises(ValueError, match="8 characters"):
        module._prompt_credentials()


def test_prompt_rejects_empty_email(monkeypatch):
    """Whitespace-only env var → empty after strip → prompt → empty input → ValueError."""
    monkeypatch.setenv("NEW_ADMIN_EMAIL", "   ")
    monkeypatch.delenv("NEW_ADMIN_PASSWORD", raising=False)

    import scripts.reset_admin as module
    with patch("builtins.input", return_value="   "), \
         patch("getpass.getpass", return_value="irrelevant"):
        with pytest.raises(ValueError, match="Email must not be empty"):
            module._prompt_credentials()


def test_prompt_mismatch_raises(monkeypatch):
    """Interactive confirmation mismatch → ValueError."""
    monkeypatch.delenv("NEW_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("NEW_ADMIN_PASSWORD", raising=False)

    import scripts.reset_admin as module
    with patch("builtins.input", return_value="ui@example.com"), \
         patch("getpass.getpass", side_effect=["password123", "different123"]):
        with pytest.raises(ValueError, match="do not match"):
            module._prompt_credentials()
