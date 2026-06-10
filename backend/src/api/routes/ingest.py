"""Ingest routes — Document upload and management.

POST /api/ingest         — Upload and process a document
GET  /api/documents      — List all documents
DELETE /api/documents/:id — Delete a document
"""

from fastapi import APIRouter, Depends, File, Query, UploadFile

from src.api.dependencies import verify_api_key
from src.core.schemas import DocumentListResponse, IngestResponse
from src.services.ingest_service import IngestService

router = APIRouter()
_service = IngestService()


@router.post("/ingest", response_model=IngestResponse, status_code=201)
async def ingest_document(
    file: UploadFile = File(...),
    chunk_strategy: str = Query(default="recursive", pattern="^(recursive|semantic)$"),
    api_key: str = Depends(verify_api_key),
):
    """Upload a document — loads, chunks, embeds, and stores in vector DB.

    Supported formats: PDF, DOCX, TXT, MD
    Max file size: 10MB
    """
    result = await _service.ingest(
        file=file,
        chunk_strategy=chunk_strategy,
    )
    return result


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    api_key: str = Depends(verify_api_key),
):
    """List all ingested documents with pagination."""
    result = await _service.list_documents(page=page, limit=limit, status=status)
    return result


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Delete a document and its vectors from the system."""
    result = await _service.delete_document(document_id)
    return result
