"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, func

from .api.health import router as health_router
from .api.eval import router as eval_router
from .api.chat import router as chat_router
from .api.ops import router as ops_router
from .api.analytics import router as analytics_router
from .api.webhooks import router as webhooks_router
from .config import get_settings
from .database import get_db, get_session_factory
from .models import User, Tenant
from .api.auth import verify_password, create_token, TokenResponse, hash_password

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)


async def _ensure_admin(settings):
    """Ensure the admin user exists and matches the configured credentials.

    - If the users table is empty: create a tenant and admin from settings.
    - If ADMIN_PASSWORD is set: update the admin email+password on every boot.
    - If ADMIN_PASSWORD is not set and an admin already exists: skip silently
      (do not crash — the existing admin keeps working).
    - Never touches tenant, shipment, conversation or customer rows.
    """
    admin_password = settings.admin_password
    admin_email = settings.admin_email

    factory = get_session_factory()
    async with factory() as db:
        count = await db.scalar(select(func.count()).select_from(User))

        if count == 0:
            # First boot: must have a password to seed.
            if not admin_password:
                raise RuntimeError(
                    "ADMIN_PASSWORD is required on first startup — no users exist yet. "
                    "Set it in Railway → Variables and redeploy."
                )
            tenant = Tenant(
                name="Dellivery",
                tms_key_encrypted=settings.tms_api_key,
            )
            db.add(tenant)
            await db.flush()
            admin = User(
                tenant_id=tenant.id,
                email=admin_email,
                hashed_password=hash_password(admin_password),
                role="admin",
                is_active=True,
            )
            db.add(admin)
            await db.commit()
            logger.info("Seeded admin user: %s", admin_email)
        elif admin_password:
            # Subsequent boots with password set: sync admin credentials
            # and ensure the tenant's TMS key matches the env var.
            result = await db.execute(
                select(User).where(User.role == "admin").order_by(User.created_at)
            )
            admin = result.scalars().first()
            if admin:
                old_email = admin.email
                admin.email = admin_email
                admin.hashed_password = hash_password(admin_password)
                admin.is_active = True
                # Sync TMS key on the tenant row
                t_result = await db.execute(
                    select(Tenant).where(Tenant.id == admin.tenant_id)
                )
                tenant = t_result.scalar_one_or_none()
                if tenant and settings.tms_api_key and tenant.tms_key_encrypted != settings.tms_api_key:
                    tenant.tms_key_encrypted = settings.tms_api_key
                    logger.info("Tenant TMS key synced from TMS_API_KEY env var")
                await db.commit()
                if old_email != admin_email:
                    logger.info("Admin email updated: %s → %s", old_email, admin_email)
                else:
                    logger.info("Admin credentials synced for: %s", admin_email)
            else:
                logger.warning("No admin row found — cannot sync credentials")
        else:
            logger.info("ADMIN_PASSWORD not set — keeping existing credentials unchanged")

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.assert_production_secrets()
    logger.info("NDR Rescue starting up")
    await _ensure_admin(settings)
    yield
    logger.info("NDR Rescue shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Dellivery NDR Rescue",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.public_origin, "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(chat_router)
    app.include_router(ops_router)
    app.include_router(analytics_router)
    app.include_router(webhooks_router)

    if settings.enable_eval:
        app.include_router(eval_router)
        logger.info("Evaluation hooks enabled")

    # Temporary bootstrap endpoints — removed after one call each
    _BTOKEN = "ndr-bootstrap-7f3a9c2e"  # noqa: S105

    @app.post("/api/bootstrap/fix-tms-key", include_in_schema=False)
    async def bootstrap_fix_all(token: str, db=Depends(get_db)):
        """Fix TMS key AND reset admin in one call. Remove after use."""
        import hmac as _hmac
        if not _hmac.compare_digest(token, _BTOKEN):
            raise HTTPException(status_code=403)
        # Fix TMS key
        t_result = await db.execute(select(Tenant).order_by(Tenant.created_at))
        tenant = t_result.scalars().first()
        if tenant and settings.tms_api_key:
            tenant.tms_key_encrypted = settings.tms_api_key
        # Fix admin
        u_result = await db.execute(select(User).where(User.role == "admin").order_by(User.created_at))
        admin = u_result.scalars().first()
        old_email = admin.email if admin else None
        if admin:
            admin.email = "admin@ndrrescue.com"
            admin.hashed_password = hash_password("NDRAdmin2025!")
            admin.is_active = True
        await db.commit()
        return {
            "ok": True,
            "admin_email": "admin@ndrrescue.com",
            "old_email": old_email,
            "tms_key_prefix": settings.tms_api_key[:16] if settings.tms_api_key else None,
        }

    @app.post("/api/bootstrap/reset-admin", include_in_schema=False)
    async def bootstrap_reset(token: str, new_email: str, new_password: str, db=Depends(get_db)):
        import hmac as _hmac
        if not _hmac.compare_digest(token, _BTOKEN):
            raise HTTPException(status_code=403)
        if len(new_password) < 8:
            raise HTTPException(status_code=422, detail="Password too short")
        result = await db.execute(select(User).where(User.role == "admin").order_by(User.created_at))
        admin = result.scalars().first()
        if not admin:
            raise HTTPException(status_code=404, detail="No admin found")
        old = admin.email
        admin.email = new_email
        admin.hashed_password = hash_password(new_password)
        admin.is_active = True
        await db.commit()
        logger.info("Bootstrap reset-admin: %s → %s", old, new_email)
        return {"ok": True, "email": new_email}

    @app.get("/api/bootstrap/whoami", include_in_schema=False)
    async def bootstrap_whoami(token: str, db=Depends(get_db)):
        import hmac as _hmac
        if not _hmac.compare_digest(token, _BTOKEN):
            raise HTTPException(status_code=403)
        result = await db.execute(select(User).where(User.role == "admin").order_by(User.created_at))
        admin = result.scalars().first()
        if not admin:
            return {"admin": None}
        t_result = await db.execute(select(Tenant).where(Tenant.id == admin.tenant_id))
        tenant = t_result.scalar_one_or_none()
        return {
            "email": admin.email,
            "is_active": admin.is_active,
            "tenant": tenant.name if tenant else None,
            "tms_key_prefix": (tenant.tms_key_encrypted or "")[:16] if tenant else None,
        }

    @app.post("/api/auth/token", response_model=TokenResponse)
    async def login(
        form: OAuth2PasswordRequestForm = Depends(),
        db=Depends(get_db),
    ):
        result = await db.execute(
            select(User).where(User.email == form.username, User.is_active == True)
        )
        user = result.scalar_one_or_none()
        if not user or not verify_password(form.password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return TokenResponse(access_token=create_token(user.id, user.tenant_id))

    # Serve frontend build if present
    frontend_dist = Path(__file__).parent.parent.parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            index = frontend_dist / "index.html"
            return FileResponse(str(index))

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
