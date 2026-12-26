"""Tests for database URL normalization.

Verifies that normalize_async_db_url() always produces a URL that
SQLAlchemy's asyncpg dialect accepts, regardless of what the host
(Railway, Render, Heroku, etc.) injects as DATABASE_URL.
"""
import pytest
from app.database import normalize_async_db_url


# ── Inputs that must be rewritten ────────────────────────────────────────────

@pytest.mark.parametrize("raw,expected", [
    # Railway / Heroku style
    (
        "postgresql://user:pass@host:5432/db",
        "postgresql+asyncpg://user:pass@host:5432/db",
    ),
    # Render / older Heroku style
    (
        "postgres://user:pass@host:5432/db",
        "postgresql+asyncpg://user:pass@host:5432/db",
    ),
    # Bare host, no port
    (
        "postgresql://user:pass@hostname/dbname",
        "postgresql+asyncpg://user:pass@hostname/dbname",
    ),
    # postgres:// with query params
    (
        "postgres://ndr:secret@db.railway.internal:5432/railway?sslmode=require",
        "postgresql+asyncpg://ndr:secret@db.railway.internal:5432/railway?sslmode=require",
    ),
])
def test_plain_urls_are_rewritten(raw, expected):
    assert normalize_async_db_url(raw) == expected


# ── Inputs that must pass through unchanged ───────────────────────────────────

@pytest.mark.parametrize("url", [
    "postgresql+asyncpg://user:pass@host:5432/db",
    "postgresql+asyncpg://ndr:ndr@localhost:5432/ndr_rescue",
    "sqlite+aiosqlite:///:memory:",
])
def test_already_correct_urls_are_unchanged(url):
    assert normalize_async_db_url(url) == url


# ── Idempotency: calling twice must not double-rewrite ───────────────────────

def test_idempotent():
    url = "postgresql://user:pass@host:5432/db"
    once = normalize_async_db_url(url)
    twice = normalize_async_db_url(once)
    assert once == twice


# ── The rewritten URL must never contain psycopg2 or a bare postgresql:// ────

@pytest.mark.parametrize("raw", [
    "postgresql://u:p@h:5432/d",
    "postgres://u:p@h:5432/d",
])
def test_no_psycopg2_driver_in_result(raw):
    result = normalize_async_db_url(raw)
    assert "psycopg2" not in result
    assert result.startswith("postgresql+asyncpg://")
