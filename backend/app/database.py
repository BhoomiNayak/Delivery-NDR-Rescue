from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from .config import get_settings


def normalize_async_db_url(url: str) -> str:
    """Return a URL that SQLAlchemy's asyncpg dialect will accept.

    Railway (and many other hosts) provide a plain ``postgresql://`` or
    ``postgres://`` connection string.  SQLAlchemy maps those to the
    synchronous psycopg2 driver, which is not installed and not wanted.
    This function rewrites those prefixes to ``postgresql+asyncpg://`` so
    the async engine always receives the correct driver specifier.

    Already-correct ``postgresql+asyncpg://`` URLs are returned unchanged.
    """
    for plain in ("postgres://", "postgresql://"):
        if url.startswith(plain):
            return "postgresql+asyncpg://" + url[len(plain):]
    return url


_engine = None
_session_factory = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            normalize_async_db_url(settings.database_url),
            echo=False,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )
    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(), expire_on_commit=False, class_=AsyncSession
        )
    return _session_factory


async def get_db() -> AsyncSession:
    factory = get_session_factory()
    async with factory() as session:
        yield session
