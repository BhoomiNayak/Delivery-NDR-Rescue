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


async def _seed_admin_if_empty(settings):
    """Create the default admin user and tenant on first startup."""
    factory = get_session_factory()
    async with factory() as db:
        count = await db.scalar(select(func.count()).select_from(User))
        if count == 0:
            admin_password = settings.admin_password
            if not admin_password:
                raise RuntimeError(
                    "ADMIN_PASSWORD environment variable is required on first startup. "
                    "Set it to a strong password before deploying."
                )
            tenant = Tenant(
                name="Dellivery",
                tms_key_encrypted=settings.tms_api_key,
            )
            db.add(tenant)
            await db.flush()
            admin = User(
                tenant_id=tenant.id,
                email=settings.admin_email,
                hashed_password=hash_password(admin_password),
                role="admin",
            )
            db.add(admin)
            await db.commit()
            logger.info("Seeded admin user: %s", settings.admin_email)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.assert_production_secrets()
    logger.info("NDR Rescue starting up")
    await _seed_admin_if_empty(settings)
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
