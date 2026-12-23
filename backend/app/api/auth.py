"""Desk authentication (JWT). Customers use scoped tokens, not JWTs."""
from __future__ import annotations
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..models import User


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


try:
    from passlib.context import CryptContext
    _pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    def _bcrypt_hash(plain: str) -> str:
        return _pwd_context.hash(plain)
    def _bcrypt_verify(plain: str, hashed: str) -> bool:
        if hashed.startswith("sha256:"):
            # Legacy sha256 hash
            return _sha256_verify(plain, hashed)
        return _pwd_context.verify(plain, hashed)
    _use_bcrypt = True
except Exception:
    _use_bcrypt = False

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


def _sha256_hash(plain: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), 100000).hex()
    return f"sha256:{salt}:{h}"


def _sha256_verify(plain: str, stored: str) -> bool:
    parts = stored.split(":")
    if len(parts) != 3:
        return False
    _, salt, expected = parts
    h = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), 100000).hex()
    return hmac.compare_digest(h, expected)


def hash_password(plain: str) -> str:
    if _use_bcrypt:
        try:
            return _bcrypt_hash(plain)
        except Exception:
            pass
    return _sha256_hash(plain)


def verify_password(plain: str, stored: str) -> bool:
    if stored.startswith("sha256:"):
        return _sha256_verify(plain, stored)
    if _use_bcrypt:
        try:
            return _bcrypt_verify(plain, stored)
        except Exception:
            pass
    return False


def create_token(user_id: str, tenant_id: str) -> str:
    settings = get_settings()
    exp = datetime.utcnow() + timedelta(minutes=settings.desk_jwt_expire_minutes)
    payload = {"sub": user_id, "tenant": tenant_id, "exp": exp}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.desk_jwt_algorithm)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    settings = get_settings()
    creds_exc = HTTPException(status_code=401, detail="Invalid credentials")
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.desk_jwt_algorithm])
        user_id: str = payload.get("sub")
        if not user_id:
            raise creds_exc
    except JWTError:
        raise creds_exc
    result = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
    user = result.scalar_one_or_none()
    if not user:
        raise creds_exc
    return user
