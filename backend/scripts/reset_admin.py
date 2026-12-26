"""
One-time CLI tool: reset the email and password of the admin user.

Usage (interactive):
    python -m scripts.reset_admin

Usage (non-interactive via env vars, e.g. Railway one-off command):
    NEW_ADMIN_EMAIL=you@example.com NEW_ADMIN_PASSWORD=s3cr3t python -m scripts.reset_admin

The script:
- Reads NEW_ADMIN_EMAIL and NEW_ADMIN_PASSWORD from the environment when set,
  otherwise prompts interactively (password via getpass so it is never echoed).
- Finds the first user with role='admin', sets the new email and a fresh
  bcrypt/sha256 hash, marks the account active, and commits — one UPDATE,
  nothing else touched.
- Exits non-zero on any error so Railway marks the one-off as failed.
- Never logs or prints the password.
"""
from __future__ import annotations

import asyncio
import getpass
import logging
import os
import sys

from sqlalchemy import select

# Allow running as  python -m scripts.reset_admin  from backend/
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.api.auth import hash_password
from app.database import get_session_factory, normalize_async_db_url
from app.models.tenant import User

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)


def _prompt_credentials() -> tuple[str, str]:
    """Return (email, password) from env vars or interactive prompts."""
    email = os.environ.get("NEW_ADMIN_EMAIL", "").strip()
    password = os.environ.get("NEW_ADMIN_PASSWORD", "")

    if not email:
        # Only prompt when the env var was absent or genuinely empty.
        # A whitespace-only env value is treated as "not set" (stripped above).
        email = input("New admin email: ").strip()
    if not email:
        raise ValueError("Email must not be empty.")

    if not password:
        password = getpass.getpass("New admin password: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            raise ValueError("Passwords do not match.")

    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")

    return email, password


async def _reset(email: str, password: str) -> None:
    factory = get_session_factory()
    async with factory() as db:
        result = await db.execute(
            select(User).where(User.role == "admin").order_by(User.created_at)
        )
        admin = result.scalars().first()

        if admin is None:
            logger.error(
                "No admin user found in the database. "
                "The seed may not have run — check startup logs."
            )
            sys.exit(1)

        old_email = admin.email
        admin.email = email
        admin.hashed_password = hash_password(password)
        admin.is_active = True

        await db.commit()

    # Log email change but never the password.
    if old_email != email:
        logger.info("Admin email updated: %s → %s", old_email, email)
    else:
        logger.info("Admin password reset for: %s", email)
    logger.info("Done. You can now log in at /api/docs or the desk UI.")


def main() -> None:
    try:
        email, password = _prompt_credentials()
    except (ValueError, KeyboardInterrupt) as exc:
        logger.error("Aborted: %s", exc)
        sys.exit(1)

    asyncio.run(_reset(email, password))


if __name__ == "__main__":
    main()
