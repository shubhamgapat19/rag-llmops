"""Ingest Service — Document upload and processing pipeline.

Takes a raw file and makes it searchable in the RAG system:

1. Validate file (type, size)
2. Load document (extract text from PDF/DOCX/TXT/MD)
3. Split into chunks (recursive or semantic)
4. Embed chunks (BGE-base, 768-dim)
5. Store in Qdrant (vectors + metadata)
6. Save metadata in PostgreSQL
7. Invalidate cache (old answers might be stale)

This is the "write path" — query_service is the "read path."
"""

import logging
from uuid import uuid4

from fastapi import UploadFile
from langchain_community.document_loaders import (
    Docx2txtLoader,
    PyPDFLoader,
    TextLoader,
    UnstructuredMarkdownLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.core.config import settings
from src.core.database import get_db, get_qdrant, get_redis
from src.core.exceptions import FileTooLargeError, ValidationError
from src.core.schemas import DocumentListResponse, DocumentResponse, IngestResponse
from src.repositories.cache_repo import CacheRepo
from src.repositories.metadata_repo import MetadataRepo
from src.repositories.vector_repo import VectorRepo

logger = logging.getLogger(__name__)

# Supported file types
ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "text/plain": "txt",
    "text/markdown": "md",
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


class IngestService:
    """Handles document upload, processing, and storage."""

    def __init__(self):
        self._embedder = None

    def _get_embedder(self):
        """Lazy-load embedding model."""
        if self._embedder is None:
            from fastembed import TextEmbedding

            self._embedder = TextEmbedding(model_name=settings.EMBEDDING_MODEL)
        return self._embedder

    # ----------------------------------------------------------
    # Main ingest pipeline
    # ----------------------------------------------------------

    async def ingest(
        self,
        file: UploadFile,
        chunk_strategy: str = "recursive",
    ) -> IngestResponse:
        """Process and store a document.

        Args:
            file: Uploaded file (PDF, DOCX, TXT, MD)
            chunk_strategy: "recursive" (fixed size) or "semantic" (by meaning)

        Returns:
            IngestResponse with document ID and chunk count
        """
        # --- Step 1: Validate ---
        self._validate_file(file)

        # --- Step 2: Read file content ---
        content = await file.read()
        file_size = len(content)

        if file_size > MAX_FILE_SIZE:
            raise FileTooLargeError(
                f"File size {file_size / 1024 / 1024:.1f}MB exceeds "
                f"limit of {MAX_FILE_SIZE / 1024 / 1024:.0f}MB"
            )

        # --- Step 3: Extract text ---
        text = await self._extract_text(file, content)

        if not text.strip():
            raise ValidationError("Document appears to be empty or unreadable.")

        # --- Step 4: Split into chunks ---
        chunks = self._split_text(text, chunk_strategy)

        # --- Step 5: Embed chunks ---
        embeddings = self._embed_chunks([c["text"] for c in chunks])

        # --- Step 6 & 7: Store in databases ---
        async for session in get_db():
            async for redis in get_redis():
                qdrant = get_qdrant()

                metadata_repo = MetadataRepo(session)
                vector_repo = VectorRepo(qdrant)
                cache_repo = CacheRepo(redis)

                # Ensure Qdrant collection exists
                await vector_repo.ensure_collection()

                # Save document metadata to PostgreSQL
                doc = await metadata_repo.create_document(
                    filename=file.filename or "unknown",
                    file_size=file_size,
                    content_type=file.content_type or "unknown",
                    chunk_count=len(chunks),
                    chunk_strategy=chunk_strategy,
                )

                # Prepare points for Qdrant
                points = [
                    {
                        "id": str(uuid4()),
                        "vector": embeddings[i],
                        "payload": {
                            "text": chunks[i]["text"],
                            "document_id": doc.id,
                            "chunk_index": i,
                            "metadata": {
                                "filename": file.filename,
                                "page": chunks[i].get("page", None),
                                "chunk_strategy": chunk_strategy,
                            },
                        },
                    }
                    for i in range(len(chunks))
                ]

                # Store vectors in Qdrant
                await vector_repo.upsert_chunks(points)

                # Invalidate cache (new docs may change answers)
                await cache_repo.invalidate_cache()

                logger.info(
                    f"Ingested document: {file.filename} "
                    f"({len(chunks)} chunks, {file_size} bytes)"
                )

                return IngestResponse(
                    document_id=doc.id,
                    filename=doc.filename,
                    chunk_count=len(chunks),
                    file_size=file_size,
                    status="completed",
                    message=f"Successfully ingested {file.filename} "
                    f"into {len(chunks)} searchable chunks.",
                )

    # ----------------------------------------------------------
    # Document listing
    # ----------------------------------------------------------

    async def list_documents(
        self,
        page: int = 1,
        limit: int = 20,
        status: str | None = None,
    ) -> DocumentListResponse:
        """List all ingested documents with pagination."""
        async for session in get_db():
            metadata_repo = MetadataRepo(session)
            docs, total = await metadata_repo.list_documents(
                page=page, limit=limit, status=status
            )

            return DocumentListResponse(
                documents=[
                    DocumentResponse(
                        id=doc.id,
                        filename=doc.filename,
                        file_size=doc.file_size,
                        chunk_count=doc.chunk_count,
                        status=doc.status,
                        created_at=doc.created_at,
                    )
                    for doc in docs
                ],
                total=total,
                page=page,
                limit=limit,
            )

    # ----------------------------------------------------------
    # Document deletion
    # ----------------------------------------------------------

    async def delete_document(self, document_id: str) -> dict:
        """Delete a document and all its vectors."""
        async for session in get_db():
            async for redis in get_redis():
                qdrant = get_qdrant()

                metadata_repo = MetadataRepo(session)
                vector_repo = VectorRepo(qdrant)
                cache_repo = CacheRepo(redis)

                # Delete vectors from Qdrant
                await vector_repo.delete_by_document_id(document_id)

                # Delete metadata from PostgreSQL
                deleted = await metadata_repo.delete_document(document_id)

                if not deleted:
                    from src.core.exceptions import NotFoundError

                    raise NotFoundError("Document", document_id)

                # Invalidate cache
                await cache_repo.invalidate_cache()

                return {
                    "message": f"Document {document_id} deleted successfully",
                    "document_id": document_id,
                }

    # ----------------------------------------------------------
    # Private helpers
    # ----------------------------------------------------------

    def _validate_file(self, file: UploadFile) -> None:
        """Validate file type."""
        if not file.content_type or file.content_type not in ALLOWED_TYPES:
            allowed = ", ".join(ALLOWED_TYPES.values())
            raise ValidationError(
                f"Unsupported file type: {file.content_type}. "
                f"Allowed: {allowed}"
            )

    async def _extract_text(self, file: UploadFile, content: bytes) -> str:
        """Extract text from file based on type.

        Uses LangChain document loaders — this is a good use of LangChain
        because loaders handle dozens of formats with edge cases.
        """
        import tempfile
        import os

        # Write to temp file (loaders need file path)
        suffix = f".{ALLOWED_TYPES.get(file.content_type, 'txt')}"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            if file.content_type == "application/pdf":
                loader = PyPDFLoader(tmp_path)
            elif file.content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                loader = Docx2txtLoader(tmp_path)
            elif file.content_type == "text/markdown":
                loader = UnstructuredMarkdownLoader(tmp_path)
            else:
                loader = TextLoader(tmp_path)

            documents = loader.load()
            # Combine all pages/sections into one text
            text = "\n\n".join(doc.page_content for doc in documents)
            return text

        finally:
            os.unlink(tmp_path)  # Clean up temp file

    def _split_text(
        self,
        text: str,
        strategy: str = "recursive",
    ) -> list[dict]:
        """Split text into chunks using specified strategy.

        Returns list of dicts: [{"text": "...", "page": None}]
        """
        if strategy == "recursive":
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=settings.CHUNK_SIZE,
                chunk_overlap=settings.CHUNK_OVERLAP,
                separators=["\n\n", "\n", ". ", " ", ""],
            )
        else:
            # Semantic chunking — for now use same splitter
            # TODO: Add semantic splitter (split by meaning changes)
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=settings.CHUNK_SIZE,
                chunk_overlap=settings.CHUNK_OVERLAP,
                separators=["\n\n", "\n", ". ", " ", ""],
            )

        docs = splitter.create_documents([text])

        return [
            {"text": doc.page_content, "page": None}
            for doc in docs
        ]

    def _embed_chunks(self, texts: list[str]) -> list[list[float]]:
        """Embed all chunks using FastEmbed BGE model.

        Args:
            texts: List of chunk texts

        Returns:
            List of embedding vectors (768-dim each)
        """
        embedder = self._get_embedder()
        embeddings = list(embedder.embed(texts))
        return [emb.tolist() for emb in embeddings]
