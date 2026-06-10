"""Tracer — Request-level observability and logging.

Records everything about each RAG request:
- What question was asked
- Which chunks were retrieved (and their scores)
- Which prompt version was used
- Which model answered (and why — preference or fallback?)
- How long each step took
- Whether guardrails flagged anything
- Cost of the request

Why this matters:
- Debug: "Why did the system give a bad answer last Tuesday at 3pm?"
- Optimize: "Which step is the bottleneck? Retrieval or generation?"
- Demonstrate: Show interviewers a full trace dashboard
"""

import time
from dataclasses import dataclass, field
from uuid import uuid4

from src.repositories.metadata_repo import MetadataRepo


@dataclass
class TraceSpan:
    """A single step within a trace (like a stopwatch for one operation)."""

    name: str
    start_time: float = 0.0
    end_time: float = 0.0
    metadata: dict = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        """Duration in milliseconds."""
        if self.end_time == 0:
            return 0.0
        return (self.end_time - self.start_time) * 1000


@dataclass
class TraceContext:
    """Full trace of a single request — collects all spans and metadata."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    question: str = ""
    answer: str = ""

    # Model info
    model: str = ""
    model_was_fallback: bool = False

    # Tokens and cost
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0

    # RAG info
    chunks_retrieved: int = 0
    chunks_after_rerank: int = 0
    context_chunks: list[dict] = field(default_factory=list)
    top_chunk_score: float = 0.0

    # Prompt info
    prompt_version: int = 0

    # Cache
    cache_hit: bool = False
    cache_similarity_score: float = 0.0

    # Guardrails
    input_flagged: bool = False
    output_flagged: bool = False
    output_flags: list[str] = field(default_factory=list)

    # Timing
    total_start: float = 0.0
    total_end: float = 0.0
    spans: list[TraceSpan] = field(default_factory=list)

    @property
    def total_latency_ms(self) -> int:
        """Total request latency in milliseconds."""
        if self.total_end == 0:
            return 0
        return int((self.total_end - self.total_start) * 1000)

    @property
    def span_breakdown(self) -> dict[str, float]:
        """Duration of each step in milliseconds."""
        return {span.name: round(span.duration_ms, 1) for span in self.spans}


class Tracer:
    """Records and persists request traces."""

    def __init__(self, metadata_repo: MetadataRepo):
        self.metadata_repo = metadata_repo

    # ----------------------------------------------------------
    # Create and manage trace context
    # ----------------------------------------------------------

    def start_trace(self, question: str) -> TraceContext:
        """Start a new trace for an incoming request."""
        ctx = TraceContext(
            question=question,
            total_start=time.time(),
        )
        return ctx

    def start_span(self, ctx: TraceContext, name: str) -> TraceSpan:
        """Start timing a specific step (retrieval, rerank, generation, etc.)."""
        span = TraceSpan(name=name, start_time=time.time())
        ctx.spans.append(span)
        return span

    def end_span(self, span: TraceSpan, **metadata) -> None:
        """Stop timing a step and attach metadata."""
        span.end_time = time.time()
        span.metadata.update(metadata)

    def end_trace(self, ctx: TraceContext) -> None:
        """Mark trace as complete."""
        ctx.total_end = time.time()

    # ----------------------------------------------------------
    # Persist trace to database
    # ----------------------------------------------------------

    async def save_trace(self, ctx: TraceContext) -> None:
        """Save the completed trace to PostgreSQL for dashboard display."""
        await self.metadata_repo.create_trace(
            question=ctx.question,
            answer=ctx.answer,
            model=ctx.model,
            latency_ms=ctx.total_latency_ms,
            tokens_in=ctx.tokens_in,
            tokens_out=ctx.tokens_out,
            cost_usd=ctx.cost_usd,
            cache_hit=ctx.cache_hit,
            context_chunks=ctx.context_chunks,
            prompt_version=ctx.prompt_version,
            guardrail_flagged=ctx.input_flagged or ctx.output_flagged,
        )

    # ----------------------------------------------------------
    # Structured log output (for console/file logging)
    # ----------------------------------------------------------

    def to_log_dict(self, ctx: TraceContext) -> dict:
        """Convert trace to a structured log entry.

        This can be sent to CloudWatch, printed to console,
        or stored in a log file for debugging.
        """
        return {
            "trace_id": ctx.trace_id,
            "question": ctx.question[:100],  # Truncate for logs
            "answer_length": len(ctx.answer),
            "model": ctx.model,
            "model_was_fallback": ctx.model_was_fallback,
            "latency_ms": ctx.total_latency_ms,
            "tokens_in": ctx.tokens_in,
            "tokens_out": ctx.tokens_out,
            "cost_usd": ctx.cost_usd,
            "cache_hit": ctx.cache_hit,
            "chunks_retrieved": ctx.chunks_retrieved,
            "top_chunk_score": ctx.top_chunk_score,
            "prompt_version": ctx.prompt_version,
            "guardrail_flagged": ctx.input_flagged or ctx.output_flagged,
            "span_breakdown": ctx.span_breakdown,
        }
