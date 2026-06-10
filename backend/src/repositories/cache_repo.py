"""Cache repository — Redis operations.

Handles two concerns:
1. Semantic cache: Store/retrieve answers by query embedding similarity
2. Rate limiting: Track API usage per key per minute
"""

import hashlib
import json

from redis.asyncio import Redis

from src.core.config import settings


class CacheRepo:
    """Repository for Redis cache and rate limiting."""

    def __init__(self, client: Redis):
        self.client = client
        self.cache_ttl = settings.CACHE_TTL_SECONDS
        self.rate_limit = settings.RATE_LIMIT_PER_MINUTE

    # ----------------------------------------------------------
    # SEMANTIC CACHE
    # ----------------------------------------------------------

    def _make_cache_key(self, question: str) -> str:
        """Create a deterministic cache key from question text.

        Uses MD5 hash of lowercased, stripped question.
        Not for security — just for consistent key generation.
        """
        normalized = question.lower().strip()
        question_hash = hashlib.md5(normalized.encode()).hexdigest()
        return f"cache:query:{question_hash}"

    async def get_cached_answer(self, question: str) -> dict | None:
        """Check if we have a cached answer for this question.

        Returns:
            Dict with answer, sources, model, etc. or None if miss.
        """
        key = self._make_cache_key(question)
        cached = await self.client.get(key)

        if cached:
            return json.loads(cached)
        return None

    async def set_cached_answer(
        self,
        question: str,
        answer: str,
        sources: list[dict],
        model: str,
    ) -> None:
        """Cache a query result.

        Args:
            question: The original question (used to generate key)
            answer: The generated answer text
            sources: List of source chunks used
            model: Which model generated the answer
        """
        key = self._make_cache_key(question)
        value = json.dumps({
            "answer": answer,
            "sources": sources,
            "model": model,
            "cached": True,
        })

        await self.client.set(key, value, ex=self.cache_ttl)

    async def invalidate_cache(self, pattern: str = "cache:query:*") -> int:
        """Delete cached answers matching pattern. Returns count deleted."""
        keys = []
        async for key in self.client.scan_iter(match=pattern, count=100):
            keys.append(key)

        if keys:
            return await self.client.delete(*keys)
        return 0

    # ----------------------------------------------------------
    # RATE LIMITING
    # ----------------------------------------------------------

    async def check_rate_limit(self, api_key: str) -> tuple[bool, int]:
        """Check if API key is within rate limit.

        Uses sliding window counter (per minute).

        Returns:
            (is_allowed, remaining_requests)
        """
        key = f"rate:{api_key}"

        # Increment counter
        current = await self.client.incr(key)

        # Set expiry on first request (60 second window)
        if current == 1:
            await self.client.expire(key, 60)

        remaining = max(0, self.rate_limit - current)
        is_allowed = current <= self.rate_limit

        return is_allowed, remaining

    async def get_rate_limit_info(self, api_key: str) -> dict:
        """Get current rate limit status for an API key."""
        key = f"rate:{api_key}"
        current = await self.client.get(key)
        ttl = await self.client.ttl(key)

        used = int(current) if current else 0
        return {
            "limit": self.rate_limit,
            "used": used,
            "remaining": max(0, self.rate_limit - used),
            "resets_in_seconds": max(0, ttl),
        }

    # ----------------------------------------------------------
    # HEALTH
    # ----------------------------------------------------------

    async def ping(self) -> bool:
        """Check Redis connection health."""
        try:
            return await self.client.ping()
        except Exception:
            return False

    async def get_cache_stats(self) -> dict:
        """Get cache usage stats."""
        info = await self.client.info("memory")
        cache_keys = 0
        async for _ in self.client.scan_iter(match="cache:query:*", count=100):
            cache_keys += 1

        return {
            "cached_queries": cache_keys,
            "memory_used_mb": round(info.get("used_memory", 0) / 1024 / 1024, 2),
        }
