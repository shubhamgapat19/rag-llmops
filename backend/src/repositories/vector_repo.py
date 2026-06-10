"""Vector repository — Qdrant operations.

Handles all vector database interactions:
- Store document chunks with embeddings
- Similarity search (cosine)
- Delete vectors by document ID
- Collection management
"""

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    QueryResponse,
    VectorParams,
)

from src.core.config import settings


COLLECTION_NAME = settings.QDRANT_COLLECTION


class VectorRepo:
    """Repository for Qdrant vector operations."""

    def __init__(self, client: AsyncQdrantClient):
        self.client = client

    # ----------------------------------------------------------
    # Collection setup
    # ----------------------------------------------------------

    async def ensure_collection(self) -> None:
        """Create collection if it doesn't exist."""
        collections = await self.client.get_collections()
        existing = [c.name for c in collections.collections]

        if COLLECTION_NAME not in existing:
            await self.client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=settings.EMBEDDING_DIMENSION,  # 768 for BGE-base
                    distance=Distance.COSINE,
                ),
            )

    # ----------------------------------------------------------
    # Store
    # ----------------------------------------------------------

    async def upsert_chunks(
        self,
        points: list[dict],
    ) -> None:
        """Store embedded chunks in Qdrant.

        Args:
            points: List of dicts with keys:
                - id: str (UUID)
                - vector: list[float] (768-dim)
                - payload: dict (text, document_id, chunk_index, metadata)
        """
        qdrant_points = [
            PointStruct(
                id=point["id"],
                vector=point["vector"],
                payload=point["payload"],
            )
            for point in points
        ]

        await self.client.upsert(
            collection_name=COLLECTION_NAME,
            points=qdrant_points,
        )

    # ----------------------------------------------------------
    # Search
    # ----------------------------------------------------------

    async def search(
        self,
        query_vector: list[float],
        top_k: int = 10,
        filter_document: str | None = None,
    ) -> list[dict]:
        """Search for similar chunks.

        Args:
            query_vector: Embedded query (768-dim)
            top_k: Number of results to return
            filter_document: Optional document_id to filter by

        Returns:
            List of dicts with: id, score, text, document_id, chunk_index, metadata
        """
        search_filter = None
        if filter_document:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=filter_document),
                    )
                ]
            )

        results = await self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=top_k,
            query_filter=search_filter,
        )

        return [
            {
                "id": str(hit.id),
                "score": hit.score,
                "text": hit.payload.get("text", ""),
                "document_id": hit.payload.get("document_id", ""),
                "chunk_index": hit.payload.get("chunk_index", 0),
                "metadata": hit.payload.get("metadata", {}),
            }
            for hit in results.points
        ]

    # ----------------------------------------------------------
    # Delete
    # ----------------------------------------------------------

    async def delete_by_document_id(self, document_id: str) -> None:
        """Delete all vectors belonging to a document."""
        await self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                ]
            ),
        )

    # ----------------------------------------------------------
    # Stats
    # ----------------------------------------------------------

    async def get_collection_info(self) -> dict:
        """Get collection stats (vector count, etc.)."""
        info = await self.client.get_collection(COLLECTION_NAME)
        return {
            "vectors_count": info.vectors_count,
            "points_count": info.points_count,
            "status": info.status.value,
        }
