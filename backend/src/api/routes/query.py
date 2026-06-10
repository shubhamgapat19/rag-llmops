"""Query route — POST /api/query

This is the main RAG endpoint. Takes a question, returns an answer with sources.
Delegates all logic to QueryService — route only handles HTTP concerns.
"""

from fastapi import APIRouter, Depends

from src.api.dependencies import verify_api_key
from src.core.schemas import QueryRequest, QueryResponse
from src.services.query_service import QueryService

router = APIRouter()
_service = QueryService()


@router.post("/query", response_model=QueryResponse)
async def query_documents(
    request: QueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """Ask a question — runs the full RAG + LLMOps pipeline.

    Flow:
    1. Guardrails validate input
    2. Check semantic cache
    3. Retrieve relevant chunks (hybrid search)
    4. Rerank with cross-encoder
    5. Route to best available model
    6. Generate answer
    7. Validate output
    8. Log trace + cache result
    """
    result = await _service.query(
        question=request.question,
        top_k=request.top_k,
        use_reranker=request.use_reranker,
        filter_document=request.filter_document,
        model_preference=request.model_preference,
    )
    return result
