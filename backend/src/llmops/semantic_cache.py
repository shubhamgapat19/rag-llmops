"""Semantic Cache — Embedding-based similar question matching.

Why not just use Redis exact-match cache?
- "What is RAG?" and "Explain RAG to me" are the SAME question
- Exact match misses these → wastes LLM calls
- Semantic cache embeds the question, finds similar past questions

Flow:
1. Embed the incoming question
2. Compare against cached question embeddings (cosine similarity)
3. If similarity > threshold (0.95) → return cached answer
4. If miss → after LLM answers, store embedding + answer for next time

Cost savings: If 40% of questions are rephrased repeats, you save 40% LLM cost.
"""

import numpy as np
from fastembed import TextEmbedding

from src.core.config import settings
from src.repositories.cache_repo import CacheRepo


class SemanticCache:
    """Embedding-based semantic cache layer.

    Combines:
    - Redis (fast key-value storage for answers)
    - In-memory embedding index (for similarity search)

    For production scale, you'd use a dedicated vector store for cache.
    For our project, in-memory + Redis is sufficient.
    """

    def __init__(self, cache_repo: CacheRepo):
        self.cache_repo = cache_repo
        self.similarity_threshold = settings.CACHE_SIMILARITY_THRESHOLD

    # Shared across all instances so the index and embedder survive per-request instantiation
    _embedding_index: list[tuple[np.ndarray, str]] = []
    _embedder: TextEmbedding | None = None

    # ----------------------------------------------------------
    # Lazy-load embedding model
    # ----------------------------------------------------------

    def _get_embedder(self) -> TextEmbedding:
        """Lazy-load the embedding model (loads on first use)."""
        if SemanticCache._embedder is None:
            SemanticCache._embedder = TextEmbedding(
                model_name=settings.EMBEDDING_MODEL,
            )
        return SemanticCache._embedder

    def _embed_text(self, text: str) -> np.ndarray:
        """Embed a single text string."""
        embedder = self._get_embedder()
        embeddings = list(embedder.embed([text]))
        return np.array(embeddings[0])

    # ----------------------------------------------------------
    # Cache lookup
    # ----------------------------------------------------------

    async def get(self, question: str) -> dict | None:
        """Check if a semantically similar question was asked before.

        Steps:
        1. First try exact match in Redis (fastest)
        2. Then try semantic similarity against cached embeddings
        3. Return cached answer if similarity > threshold

        Returns:
            Cached answer dict or None if cache miss
        """
        # Step 1: Try exact match first (0ms, cheapest)
        exact_hit = await self.cache_repo.get_cached_answer(question)
        if exact_hit:
            return exact_hit

        # Step 2: Semantic similarity search
        if not self._embedding_index:
            return None  # No cached embeddings yet

        query_embedding = self._embed_text(question)

        best_score = 0.0
        best_key = None

        for cached_embedding, cache_key in self._embedding_index:
            score = self._cosine_similarity(query_embedding, cached_embedding)
            if score > best_score:
                best_score = score
                best_key = cache_key

        # Step 3: Check threshold
        if best_score >= self.similarity_threshold and best_key:
            # Found semantically similar question — fetch from Redis
            cached = await self.cache_repo.client.get(best_key)
            if cached:
                import json

                result = json.loads(cached)
                result["semantic_match_score"] = round(best_score, 4)
                return result

        return None

    # ----------------------------------------------------------
    # Cache store
    # ----------------------------------------------------------

    async def set(
        self,
        question: str,
        answer: str,
        sources: list[dict],
        model: str,
    ) -> None:
        """Cache a question-answer pair with its embedding.

        Stores:
        - Answer in Redis (for retrieval)
        - Question embedding in memory (for similarity matching)
        """
        # Store in Redis
        await self.cache_repo.set_cached_answer(
            question=question,
            answer=answer,
            sources=sources,
            model=model,
        )

        # Store embedding for semantic matching
        embedding = self._embed_text(question)
        cache_key = self.cache_repo._make_cache_key(question)
        self._embedding_index.append((embedding, cache_key))

        # Keep index bounded (prevent memory bloat)
        max_cached = 1000
        if len(SemanticCache._embedding_index) > max_cached:
            del SemanticCache._embedding_index[:-max_cached]

    # ----------------------------------------------------------
    # Cache management
    # ----------------------------------------------------------

    async def invalidate(self) -> int:
        """Clear all cached answers and embeddings."""
        self._embedding_index.clear()
        return await self.cache_repo.invalidate_cache()

    def get_stats(self) -> dict:
        """Get cache statistics."""
        return {
            "cached_embeddings": len(self._embedding_index),
            "similarity_threshold": self.similarity_threshold,
            "max_capacity": 1000,
        }

    # ----------------------------------------------------------
    # Math
    # ----------------------------------------------------------

    @staticmethod
    def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity between two vectors.

        Returns value between -1 and 1:
        - 1.0  = identical
        - 0.95+ = very similar (our threshold)
        - 0.0  = unrelated
        """
        dot_product = np.dot(a, b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(dot_product / (norm_a * norm_b))
