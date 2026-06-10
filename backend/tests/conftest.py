"""Test configuration and shared fixtures."""

import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    client = AsyncMock()
    client.get = AsyncMock(return_value=None)
    client.set = AsyncMock()
    client.incr = AsyncMock(return_value=1)
    client.expire = AsyncMock()
    client.delete = AsyncMock(return_value=0)
    client.ping = AsyncMock(return_value=True)
    client.ttl = AsyncMock(return_value=55)
    client.info = AsyncMock(return_value={"used_memory": 1024 * 1024})
    client.scan_iter = MagicMock(return_value=AsyncIterMock([]))
    return client


@pytest.fixture
def mock_qdrant():
    """Mock Qdrant async client."""
    client = AsyncMock()
    client.get_collections = AsyncMock(
        return_value=MagicMock(collections=[])
    )
    client.create_collection = AsyncMock()
    client.upsert = AsyncMock()
    client.search = AsyncMock(return_value=[])
    client.delete = AsyncMock()
    return client


@pytest.fixture
def mock_db_session():
    """Mock SQLAlchemy async session."""
    session = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.refresh = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    return session


class AsyncIterMock:
    """Helper for mocking async iterators."""

    def __init__(self, items):
        self.items = items
        self.index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.index >= len(self.items):
            raise StopAsyncIteration
        item = self.items[self.index]
        self.index += 1
        return item
