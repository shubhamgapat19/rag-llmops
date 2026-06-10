"""Database connections — PostgreSQL, Redis, Qdrant.

Creates async connection pools on app startup.
Provides dependency-injectable session/client getters for FastAPI.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from redis.asyncio import Redis
from qdrant_client import AsyncQdrantClient

from src.core.config import settings


# ============================================================
# POSTGRESQL (Async SQLAlchemy)
# ============================================================

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_ENV == "development",
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yields a DB session per request. Auto-commits or rollbacks."""
    async with async_session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


# ============================================================
# REDIS (Async)
# ============================================================

redis_client: Redis | None = None


async def get_redis() -> AsyncGenerator[Redis, None]:
    """Yields the Redis client."""
    global redis_client
    if redis_client is None:
        redis_client = Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )
    yield redis_client


# ============================================================
# QDRANT (Async)
# ============================================================

qdrant_client: AsyncQdrantClient | None = None


def get_qdrant() -> AsyncQdrantClient:
    """Returns the Qdrant async client."""
    global qdrant_client
    if qdrant_client is None:
        qdrant_client = AsyncQdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
        )
    return qdrant_client


# ============================================================
# LIFECYCLE — called from app.py
# ============================================================


async def init_databases():
    """Initialize all database connections on app startup."""
    # Test PostgreSQL connection
    async with engine.begin() as conn:
        from sqlalchemy import text
        await conn.execute(text("SELECT 1"))

    # Init Redis
    global redis_client
    redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    await redis_client.ping()

    # Init Qdrant
    global qdrant_client
    qdrant_client = AsyncQdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT,
    )


async def close_databases():
    """Close all connections on app shutdown."""
    global redis_client, qdrant_client

    if redis_client:
        await redis_client.close()
        redis_client = None

    if qdrant_client:
        await qdrant_client.close()
        qdrant_client = None

    await engine.dispose()
