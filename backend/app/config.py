from pydantic import field_validator
from pydantic_settings import BaseSettings
from functools import lru_cache

_PLACEHOLDER_SECRETS = {
    "CHANGE_ME_in_production_32plusbytes",
    "CHANGE_ME_customer_link_secret",
}


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://ndr:ndr@localhost:5432/ndr_rescue"

    @field_validator("database_url")
    @classmethod
    def _use_asyncpg_driver(cls, url: str) -> str:
        """Railway's Postgres URL names no driver; SQLAlchemy would pick psycopg2."""
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix):]
        return url

    # TMS
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""

    # Model
    model_provider: str = "gemini"
    model_api_key: str = ""
    model_name: str = "gemini-3.5-flash-lite"

    # Evaluation
    enable_eval: bool = False

    # Auth
    secret_key: str = "CHANGE_ME_in_production_32plusbytes"
    desk_jwt_algorithm: str = "HS256"
    desk_jwt_expire_minutes: int = 480

    # Customer link
    customer_link_expire_hours: int = 48
    customer_link_secret: str = "CHANGE_ME_customer_link_secret"

    # Public origin
    public_origin: str = "http://localhost:8000"

    # Admin seed credentials (required on first startup)
    admin_email: str = "admin@dellivery.in"
    admin_password: str = ""

    # Timing
    reminder_delay_minutes: int = 45
    handoff_delay_minutes: int = 90

    # Cost assumptions (USD per 1k tokens)
    model_input_price_per_1k: float = 0.00015
    model_output_price_per_1k: float = 0.0006

    # Workers
    worker_poll_interval_seconds: int = 30
    worker_lease_seconds: int = 120

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    def assert_production_secrets(self) -> None:
        """Raise at startup if placeholder secrets are still in use."""
        if self.secret_key in _PLACEHOLDER_SECRETS:
            raise RuntimeError(
                "SECRET_KEY is set to the placeholder value. "
                "Generate a real secret before deploying: "
                "python -c \"import secrets; print(secrets.token_hex(32))\""
            )
        if self.customer_link_secret in _PLACEHOLDER_SECRETS:
            raise RuntimeError(
                "CUSTOMER_LINK_SECRET is set to the placeholder value. "
                "Generate a real secret before deploying."
            )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
