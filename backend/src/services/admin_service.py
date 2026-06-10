"""Admin Service — Prompt management, model status, metrics.

Handles all admin dashboard operations:
- Prompt CRUD and A/B testing
- Model health monitoring
- Metrics aggregation for dashboard
"""

from src.core.database import get_db
from src.core.exceptions import NotFoundError
from src.core.schemas import (
    MetricsOverview,
    ModelStatus,
    ModelStatusResponse,
    PromptCreateRequest,
    PromptListResponse,
    PromptResponse,
    TraceListResponse,
    TraceResponse,
)
from src.llmops.model_router import ModelRouter
from src.repositories.metadata_repo import MetadataRepo


class AdminService:
    """Admin operations for prompts, models, and metrics."""

    def __init__(self):
        self.model_router = ModelRouter()

    # ----------------------------------------------------------
    # PROMPTS
    # ----------------------------------------------------------

    async def list_prompts(self) -> PromptListResponse:
        """List all prompt versions."""
        async for session in get_db():
            repo = MetadataRepo(session)
            prompts = await repo.list_prompts()

            return PromptListResponse(
                prompts=[
                    PromptResponse(
                        id=p.id,
                        name=p.name,
                        version=p.version,
                        template=p.template,
                        is_active=p.is_active,
                        weight=p.weight,
                        description=p.description,
                        created_at=p.created_at,
                    )
                    for p in prompts
                ],
                total=len(prompts),
            )

    async def create_prompt(self, request: PromptCreateRequest) -> PromptResponse:
        """Create a new prompt version."""
        async for session in get_db():
            repo = MetadataRepo(session)
            prompt = await repo.create_prompt(
                name=request.name,
                template=request.template,
                description=request.description,
            )

            return PromptResponse(
                id=prompt.id,
                name=prompt.name,
                version=prompt.version,
                template=prompt.template,
                is_active=prompt.is_active,
                weight=prompt.weight,
                description=prompt.description,
                created_at=prompt.created_at,
            )

    async def activate_prompt(self, prompt_id: str) -> PromptResponse:
        """Activate a prompt version (deactivates others with same name)."""
        async for session in get_db():
            repo = MetadataRepo(session)
            prompt = await repo.activate_prompt(prompt_id)

            if not prompt:
                raise NotFoundError("Prompt", prompt_id)

            return PromptResponse(
                id=prompt.id,
                name=prompt.name,
                version=prompt.version,
                template=prompt.template,
                is_active=prompt.is_active,
                weight=prompt.weight,
                description=prompt.description,
                created_at=prompt.created_at,
            )

    async def update_prompt_weight(
        self, prompt_id: str, weight: float
    ) -> PromptResponse:
        """Update A/B test weight for a prompt."""
        async for session in get_db():
            repo = MetadataRepo(session)
            prompt = await repo.update_prompt_weight(prompt_id, weight)

            if not prompt:
                raise NotFoundError("Prompt", prompt_id)

            return PromptResponse(
                id=prompt.id,
                name=prompt.name,
                version=prompt.version,
                template=prompt.template,
                is_active=prompt.is_active,
                weight=prompt.weight,
                description=prompt.description,
                created_at=prompt.created_at,
            )

    # ----------------------------------------------------------
    # MODELS
    # ----------------------------------------------------------

    async def get_model_status(self) -> ModelStatusResponse:
        """Get health info for all LLM models."""
        statuses = self.model_router.get_status()

        return ModelStatusResponse(
            models=[ModelStatus(**s) for s in statuses]
        )

    # ----------------------------------------------------------
    # METRICS
    # ----------------------------------------------------------

    async def get_metrics_overview(self, days: int = 7) -> MetricsOverview:
        """Get aggregated dashboard metrics."""
        async for session in get_db():
            repo = MetadataRepo(session)
            metrics = await repo.get_metrics_overview(days=days)

            return MetricsOverview(
                total_requests=metrics["total_requests"],
                avg_latency_ms=metrics["avg_latency_ms"],
                cache_hit_rate=metrics["cache_hit_rate"],
                total_cost_usd=metrics["total_cost_usd"],
                period_days=metrics["period_days"],
            )

    async def get_traces(
        self,
        page: int = 1,
        limit: int = 20,
        model: str | None = None,
        cache_hit: bool | None = None,
    ) -> TraceListResponse:
        """Get recent request traces."""
        async for session in get_db():
            repo = MetadataRepo(session)
            traces, total = await repo.list_traces(
                page=page, limit=limit, model=model, cache_hit=cache_hit
            )

            return TraceListResponse(
                traces=[
                    TraceResponse(
                        id=t.id,
                        question=t.question,
                        answer=t.answer,
                        model=t.model,
                        latency_ms=t.latency_ms,
                        tokens_in=t.tokens_in,
                        tokens_out=t.tokens_out,
                        cost_usd=t.cost_usd,
                        cache_hit=t.cache_hit,
                        guardrail_flagged=t.guardrail_flagged,
                        created_at=t.created_at,
                    )
                    for t in traces
                ],
                total=total,
                page=page,
                limit=limit,
            )

    async def get_cost_breakdown(self, days: int = 7) -> dict:
        """Get daily cost breakdown per model."""
        async for session in get_db():
            repo = MetadataRepo(session)
            rows = await repo.get_cost_breakdown(days=days)

            return {
                "days": days,
                "breakdown": [
                    {
                        "date": str(row.date),
                        "model": row.model,
                        "cost_usd": row.total_cost_usd,
                        "requests": row.request_count,
                        "tokens": row.total_tokens,
                    }
                    for row in rows
                ],
            }
