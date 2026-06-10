"""Unit tests for Cache Repository."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from src.core.config import settings
from src.repositories.cache_repo import CacheRepo


@pytest.fixture
def cache_repo(mock_redis):
    return CacheRepo(mock_redis)


class TestSemanticCache:
    """Test cache operations."""

    @pytest.mark.asyncio
    async def test_cache_miss_returns_none(self, cache_repo, mock_redis):
        mock_redis.get = AsyncMock(return_value=None)
        result = await cache_repo.get_cached_answer("What is RAG?")
        assert result is None

    @pytest.mark.asyncio
    async def test_cache_hit_returns_data(self, cache_repo, mock_redis):
        import json

        cached_data = json.dumps({
            "answer": "RAG is Retrieval Augmented Generation",
            "sources": [],
            "model": "gemini",
            "cached": True,
        })
        mock_redis.get = AsyncMock(return_value=cached_data)

        result = await cache_repo.get_cached_answer("What is RAG?")
        assert result is not None
        assert result["answer"] == "RAG is Retrieval Augmented Generation"
        assert result["cached"] is True

    @pytest.mark.asyncio
    async def test_set_cached_answer(self, cache_repo, mock_redis):
        await cache_repo.set_cached_answer(
            question="What is RAG?",
            answer="RAG is...",
            sources=[],
            model="gemini",
        )
        mock_redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_cache_key_normalized(self, cache_repo):
        key1 = cache_repo._make_cache_key("What is RAG?")
        key2 = cache_repo._make_cache_key("what is rag?")
        key3 = cache_repo._make_cache_key("  What is RAG?  ")
        assert key1 == key2 == key3


class TestRateLimiting:
    """Test rate limit operations."""

    @pytest.mark.asyncio
    async def test_first_request_allowed(self, cache_repo, mock_redis):
        mock_redis.incr = AsyncMock(return_value=1)
        is_allowed, remaining = await cache_repo.check_rate_limit("test-key")
        assert is_allowed is True
        assert remaining == settings.RATE_LIMIT_PER_MINUTE - 1

    @pytest.mark.asyncio
    async def test_over_limit_denied(self, cache_repo, mock_redis):
        mock_redis.incr = AsyncMock(return_value=31)
        is_allowed, remaining = await cache_repo.check_rate_limit("test-key")
        assert is_allowed is False
        assert remaining == 0

    @pytest.mark.asyncio
    async def test_ping_healthy(self, cache_repo, mock_redis):
        mock_redis.ping = AsyncMock(return_value=True)
        result = await cache_repo.ping()
        assert result is True
