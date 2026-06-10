"""Shared dependencies for API routes."""

from fastapi import Header
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis
from qdrant_client import AsyncQdrantClient

from src.core.config import settings
from src.core.database import get_db, get_redis, get_qdrant
from src.core.exceptions import UnauthorizedError


async def verify_api_key(x_api_key: str = Header(default=None)) -> str:
    """Verify the API key from X-API-Key header."""
    if not x_api_key:
        raise UnauthorizedError("Missing X-API-Key header")

    if x_api_key != settings.API_KEY:
        raise UnauthorizedError("Invalid API key")

    return x_api_key


# ============================================================
# DATABASE DEPENDENCIES (re-exported for convenience)
# ============================================================

# Routes can import from here instead of core.database directly
# This gives us a single place to change if we need to add middleware

async def get_db_session() -> AsyncSession:
    """Get async PostgreSQL session."""
    async for session in get_db():
        yield session


async def get_redis_client() -> Redis:
    """Get Redis client."""
    async for client in get_redis():
        return client


def get_qdrant_client() -> AsyncQdrantClient:
    """Get Qdrant client."""
    return get_qdrant()
