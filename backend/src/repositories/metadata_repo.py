"""Metadata repository — PostgreSQL operations.

Handles all relational database interactions:
- Documents: CRUD + status tracking
- Prompts: Version management + A/B weights
- Traces: Request logging for observability
- Cost: Daily cost aggregation
- Evals: Evaluation run storage
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.models import CostDaily, Document, EvalRun, Prompt, Trace


class MetadataRepo:
    """Repository for PostgreSQL metadata operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # ----------------------------------------------------------
    # DOCUMENTS
    # ----------------------------------------------------------

    async def create_document(
        self,
        filename: str,
        file_size: int,
        content_type: str,
        chunk_count: int,
        chunk_strategy: str,
    ) -> Document:
        """Create a new document record."""
        doc = Document(
            id=str(uuid4()),
            filename=filename,
            file_size=file_size,
            content_type=content_type,
            chunk_count=chunk_count,
            chunk_strategy=chunk_strategy,
            status="completed",
        )
        self.session.add(doc)
        await self.session.commit()
        await self.session.refresh(doc)
        return doc

    async def get_document(self, document_id: str) -> Document | None:
        """Get a document by ID."""
        result = await self.session.execute(
            select(Document).where(Document.id == document_id)
        )
        return result.scalar_one_or_none()

    async def list_documents(
        self,
        page: int = 1,
        limit: int = 20,
        status: str | None = None,
    ) -> tuple[list[Document], int]:
        """List documents with pagination. Returns (docs, total_count)."""
        query = select(Document).order_by(Document.created_at.desc())

        if status:
            query = query.where(Document.status == status)

        # Count total
        count_query = select(func.count(Document.id))
        if status:
            count_query = count_query.where(Document.status == status)
        total = (await self.session.execute(count_query)).scalar() or 0

        # Paginate
        query = query.offset((page - 1) * limit).limit(limit)
        result = await self.session.execute(query)
        docs = list(result.scalars().all())

        return docs, total

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document. Returns True if found and deleted."""
        doc = await self.get_document(document_id)
        if not doc:
            return False
        await self.session.delete(doc)
        await self.session.commit()
        return True

    # ----------------------------------------------------------
    # PROMPTS
    # ----------------------------------------------------------

    async def create_prompt(
        self,
        name: str,
        template: str,
        description: str | None = None,
    ) -> Prompt:
        """Create a new prompt version. Auto-increments version."""
        # Get next version number for this prompt name
        result = await self.session.execute(
            select(func.max(Prompt.version)).where(Prompt.name == name)
        )
        max_version = result.scalar() or 0
        next_version = max_version + 1

        prompt = Prompt(
            id=str(uuid4()),
            name=name,
            version=next_version,
            template=template,
            description=description,
            is_active=False,
            weight=0.0,
        )
        self.session.add(prompt)
        await self.session.commit()
        await self.session.refresh(prompt)
        return prompt

    async def get_prompt(self, prompt_id: str) -> Prompt | None:
        """Get a prompt by ID."""
        result = await self.session.execute(
            select(Prompt).where(Prompt.id == prompt_id)
        )
        return result.scalar_one_or_none()

    async def list_prompts(self) -> list[Prompt]:
        """List all prompts ordered by name and version."""
        result = await self.session.execute(
            select(Prompt).order_by(Prompt.name, Prompt.version.desc())
        )
        return list(result.scalars().all())

    async def get_active_prompt(self, name: str) -> Prompt | None:
        """Get the active prompt version for a given name."""
        result = await self.session.execute(
            select(Prompt).where(Prompt.name == name, Prompt.is_active == True)
        )
        return result.scalar_one_or_none()

    async def activate_prompt(self, prompt_id: str) -> Prompt | None:
        """Activate a prompt, deactivating others with same name."""
        prompt = await self.get_prompt(prompt_id)
        if not prompt:
            return None

        # Deactivate all versions with same name
        await self.session.execute(
            update(Prompt)
            .where(Prompt.name == prompt.name)
            .values(is_active=False)
        )

        # Activate this one
        prompt.is_active = True
        await self.session.commit()
        await self.session.refresh(prompt)
        return prompt

    async def update_prompt_weight(
        self, prompt_id: str, weight: float
    ) -> Prompt | None:
        """Update A/B test weight for a prompt."""
        prompt = await self.get_prompt(prompt_id)
        if not prompt:
            return None
        prompt.weight = weight
        await self.session.commit()
        await self.session.refresh(prompt)
        return prompt

    # ----------------------------------------------------------
    # TRACES
    # ----------------------------------------------------------

    async def create_trace(
        self,
        question: str,
        answer: str,
        model: str,
        latency_ms: int,
        tokens_in: int,
        tokens_out: int,
        cost_usd: float,
        cache_hit: bool,
        context_chunks: list[dict],
        prompt_version: int | None = None,
        guardrail_flagged: bool = False,
    ) -> Trace:
        """Log a request trace for observability."""
        trace = Trace(
            id=str(uuid4()),
            question=question,
            answer=answer,
            model=model,
            latency_ms=latency_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
            cache_hit=cache_hit,
            context_chunks=context_chunks,
            prompt_version=prompt_version,
            guardrail_flagged=guardrail_flagged,
        )
        self.session.add(trace)
        await self.session.commit()
        await self.session.refresh(trace)
        return trace

    async def list_traces(
        self,
        page: int = 1,
        limit: int = 20,
        model: str | None = None,
        cache_hit: bool | None = None,
    ) -> tuple[list[Trace], int]:
        """List traces with optional filters and pagination."""
        query = select(Trace).order_by(Trace.created_at.desc())

        if model:
            query = query.where(Trace.model == model)
        if cache_hit is not None:
            query = query.where(Trace.cache_hit == cache_hit)

        # Count
        count_query = select(func.count(Trace.id))
        if model:
            count_query = count_query.where(Trace.model == model)
        if cache_hit is not None:
            count_query = count_query.where(Trace.cache_hit == cache_hit)
        total = (await self.session.execute(count_query)).scalar() or 0

        # Paginate
        query = query.offset((page - 1) * limit).limit(limit)
        result = await self.session.execute(query)
        traces = list(result.scalars().all())

        return traces, total

    # ----------------------------------------------------------
    # COST
    # ----------------------------------------------------------

    async def upsert_daily_cost(
        self,
        model: str,
        cost_usd: float,
        tokens: int,
        requests: int,
    ) -> None:
        """Add to today's cost for a model. Creates row if doesn't exist."""
        today = datetime.now(timezone.utc).date()

        result = await self.session.execute(
            select(CostDaily).where(
                CostDaily.date == today,
                CostDaily.model == model,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.total_cost_usd += cost_usd
            existing.total_tokens += tokens
            existing.request_count += requests
        else:
            row = CostDaily(
                id=str(uuid4()),
                date=today,
                model=model,
                total_cost_usd=cost_usd,
                total_tokens=tokens,
                request_count=requests,
            )
            self.session.add(row)

        await self.session.commit()

    async def get_cost_breakdown(self, days: int = 7) -> list[CostDaily]:
        """Get daily cost breakdown for the last N days."""
        since = datetime.now(timezone.utc).date() - timedelta(days=days)
        result = await self.session.execute(
            select(CostDaily)
            .where(CostDaily.date >= since)
            .order_by(CostDaily.date.desc(), CostDaily.model)
        )
        return list(result.scalars().all())

    # ----------------------------------------------------------
    # METRICS (aggregated)
    # ----------------------------------------------------------

    async def get_metrics_overview(self, days: int = 7) -> dict:
        """Get aggregated metrics for the dashboard."""
        since = datetime.now(timezone.utc) - timedelta(days=days)

        # Total requests
        total_requests = (
            await self.session.execute(
                select(func.count(Trace.id)).where(Trace.created_at >= since)
            )
        ).scalar() or 0

        # Average latency
        avg_latency = (
            await self.session.execute(
                select(func.avg(Trace.latency_ms)).where(Trace.created_at >= since)
            )
        ).scalar() or 0

        # Cache hit rate
        cache_hits = (
            await self.session.execute(
                select(func.count(Trace.id)).where(
                    Trace.created_at >= since, Trace.cache_hit == True
                )
            )
        ).scalar() or 0

        cache_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0

        # Total cost
        total_cost = (
            await self.session.execute(
                select(func.sum(Trace.cost_usd)).where(Trace.created_at >= since)
            )
        ).scalar() or 0.0

        return {
            "total_requests": total_requests,
            "avg_latency_ms": round(avg_latency, 1),
            "cache_hit_rate": round(cache_rate, 1),
            "total_cost_usd": round(total_cost, 4),
            "period_days": days,
        }

    # ----------------------------------------------------------
    # EVALS
    # ----------------------------------------------------------

    async def create_eval_run(
        self,
        dataset_name: str,
        metrics: dict,
        total_questions: int,
    ) -> EvalRun:
        """Store an evaluation run result."""
        eval_run = EvalRun(
            id=str(uuid4()),
            dataset_name=dataset_name,
            metrics=metrics,
            total_questions=total_questions,
        )
        self.session.add(eval_run)
        await self.session.commit()
        await self.session.refresh(eval_run)
        return eval_run
