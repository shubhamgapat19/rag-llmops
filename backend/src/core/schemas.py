"""Pydantic schemas — API request/response DTOs.

These define what the client sends and receives.
Aligned with what services actually return.
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ============================================================
# QUERY
# ============================================================


class QueryRequest(BaseModel):
    """POST /api/query — Ask a question."""

    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=10, ge=1, le=20)
    use_reranker: bool = Field(default=True)
    filter_document: str | None = Field(default=None)
    model_preference: str | None = Field(default=None)


class SourceChunk(BaseModel):
    """A single retrieved source chunk."""

    text: str
    document_id: str
    score: float
    metadata: dict = Field(default_factory=dict)


class QueryResponse(BaseModel):
    """Response from the RAG query endpoint."""

    answer: str
    sources: list[SourceChunk]
    model: str
    cached: bool
    latency_ms: int
    trace_id: str


# ============================================================
# INGEST
# ============================================================


class IngestResponse(BaseModel):
    """Response after document ingestion."""

    document_id: str
    filename: str
    chunk_count: int
    file_size: int
    status: str
    message: str


class DocumentResponse(BaseModel):
    """Single document in list response."""

    id: str
    filename: str
    file_size: int
    chunk_count: int
    status: str
    created_at: datetime


class DocumentListResponse(BaseModel):
    """GET /api/documents — List all documents."""

    documents: list[DocumentResponse]
    total: int
    page: int
    limit: int


# ============================================================
# ADMIN — PROMPTS
# ============================================================


class PromptCreateRequest(BaseModel):
    """POST /api/admin/prompts — Create a new prompt version."""

    name: str = Field(..., min_length=1, max_length=100)
    template: str = Field(..., min_length=10)
    description: str | None = None


class PromptResponse(BaseModel):
    """Single prompt in response."""

    id: str
    name: str
    version: int
    template: str
    is_active: bool
    weight: float
    description: str | None
    created_at: datetime


class PromptListResponse(BaseModel):
    """GET /api/admin/prompts — List all prompts."""

    prompts: list[PromptResponse]
    total: int


class PromptWeightRequest(BaseModel):
    """PUT /api/admin/prompts/{id}/weight — Update A/B test weight."""

    weight: float = Field(..., ge=0.0, le=1.0)


# ============================================================
# ADMIN — MODELS
# ============================================================


class ModelStatus(BaseModel):
    """Status of a single model."""

    model: str
    is_healthy: bool
    consecutive_failures: int
    total_requests: int
    total_failures: int
    avg_latency_ms: float
    should_retry: bool


class ModelStatusResponse(BaseModel):
    """GET /api/admin/models/status"""

    models: list[ModelStatus]


# ============================================================
# METRICS
# ============================================================


class MetricsOverview(BaseModel):
    """GET /api/metrics/overview — Dashboard summary."""

    total_requests: int
    avg_latency_ms: float
    cache_hit_rate: float
    total_cost_usd: float
    period_days: int


class TraceResponse(BaseModel):
    """Single trace in list response."""

    id: str
    question: str
    answer: str | None
    model: str | None
    latency_ms: int | None
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: float | None
    cache_hit: bool
    guardrail_flagged: bool
    created_at: datetime


class TraceListResponse(BaseModel):
    """GET /api/metrics/traces — Recent traces."""

    traces: list[TraceResponse]
    total: int
    page: int
    limit: int


# ============================================================
# HEALTH
# ============================================================


class HealthResponse(BaseModel):
    """GET /health"""

    status: str
    uptime_seconds: int
    environment: str


# ============================================================
# ERROR
# ============================================================


class ErrorResponse(BaseModel):
    """Standard error response format."""

    code: str
    message: str


class EvalMetrics(BaseModel):
    """Metrics from a single eval run."""

    faithfulness: float | None = None
    relevancy: float | None = None
    correctness: float | None = None
    context_precision: float | None = None


class EvalRunResponse(BaseModel):
    """Single eval run result."""

    id: str
    dataset_name: str | None
    total_questions: int
    metrics: EvalMetrics
    created_at: datetime


class EvalListResponse(BaseModel):
    """GET /api/eval/results — List eval runs."""

    runs: list[EvalRunResponse]
    total: int
