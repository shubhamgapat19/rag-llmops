"""Query Service — The RAG + LLMOps orchestrator.

This is where everything comes together. One method, one flow:

1. Guardrails validate input
2. Check semantic cache (skip LLM if hit)
3. Embed the question
4. Retrieve relevant chunks from Qdrant
5. Rerank chunks with cross-encoder
6. Select prompt version (A/B test)
7. Format prompt with context
8. Route to best model (with fallback)
9. Validate output (guardrails)
10. Log trace + record cost + cache result

Every LLMOps component participates in every request.
"""

import logging

from fastembed import TextEmbedding
from sentence_transformers import CrossEncoder

from src.core.config import settings
from src.core.database import get_db, get_qdrant, get_redis
from src.core.schemas import QueryResponse, SourceChunk
from src.llmops.cost_tracker import CostTracker
from src.llmops.guardrails import Guardrails
from src.llmops.model_router import ModelRouter
from src.llmops.prompt_registry import PromptRegistry
from src.llmops.semantic_cache import SemanticCache
from src.llmops.tracer import Tracer
from src.repositories.cache_repo import CacheRepo
from src.repositories.metadata_repo import MetadataRepo
from src.repositories.vector_repo import VectorRepo

logger = logging.getLogger(__name__)


class QueryService:
    """Orchestrates the full RAG pipeline with LLMOps."""

    def __init__(self):
        # LLMOps components (stateless, can be re-created per request)
        self.guardrails = Guardrails()
        self.model_router = ModelRouter()
        self.prompt_registry = PromptRegistry()

        # Embedding model (lazy-loaded)
        self._embedder: TextEmbedding | None = None
        self._reranker: CrossEncoder | None = None

    # ----------------------------------------------------------
    # Lazy-load models
    # ----------------------------------------------------------

    def _get_embedder(self) -> TextEmbedding:
        if self._embedder is None:
            self._embedder = TextEmbedding(model_name=settings.EMBEDDING_MODEL)
        return self._embedder

    def _get_reranker(self) -> CrossEncoder:
        if self._reranker is None:
            self._reranker = CrossEncoder(settings.RERANKER_MODEL)
        return self._reranker

    # ----------------------------------------------------------
    # Main query pipeline
    # ----------------------------------------------------------

    async def query(
        self,
        question: str,
        top_k: int = 10,
        use_reranker: bool = True,
        filter_document: str | None = None,
        model_preference: str | None = None,
    ) -> QueryResponse:
        """Execute the full RAG + LLMOps pipeline.

        This is the method that the route calls. Everything flows from here.
        """
        # --- Setup repositories (per-request connections) ---
        async for session in get_db():
            async for redis in get_redis():
                qdrant = get_qdrant()

                metadata_repo = MetadataRepo(session)
                cache_repo = CacheRepo(redis)
                vector_repo = VectorRepo(qdrant)

                # LLMOps with repo dependencies
                tracer = Tracer(metadata_repo)
                cost_tracker = CostTracker(metadata_repo)
                semantic_cache = SemanticCache(cache_repo)

                # --- Start trace ---
                ctx = tracer.start_trace(question)

                try:
                    return await self._execute_pipeline(
                        question=question,
                        top_k=top_k,
                        use_reranker=use_reranker,
                        filter_document=filter_document,
                        model_preference=model_preference,
                        metadata_repo=metadata_repo,
                        vector_repo=vector_repo,
                        semantic_cache=semantic_cache,
                        tracer=tracer,
                        cost_tracker=cost_tracker,
                        ctx=ctx,
                    )
                except Exception as e:
                    tracer.end_trace(ctx)
                    await tracer.save_trace(ctx)
                    logger.error(f"Query failed: {e}", exc_info=True)
                    raise

    async def _execute_pipeline(
        self,
        question: str,
        top_k: int,
        use_reranker: bool,
        filter_document: str | None,
        model_preference: str | None,
        metadata_repo: MetadataRepo,
        vector_repo: VectorRepo,
        semantic_cache: SemanticCache,
        tracer: Tracer,
        cost_tracker: CostTracker,
        ctx,
    ) -> QueryResponse:
        """The actual pipeline logic (separated for readability)."""

        # ============================================================
        # STEP 1: Input Guardrails
        # ============================================================
        span = tracer.start_span(ctx, "guardrails_input")
        await self.guardrails.validate_input(question)
        tracer.end_span(span)

        # ============================================================
        # STEP 2: Check Semantic Cache
        # ============================================================
        span = tracer.start_span(ctx, "cache_lookup")
        cached = await semantic_cache.get(question)
        tracer.end_span(span)

        if cached:
            ctx.cache_hit = True
            ctx.answer = cached["answer"]
            ctx.model = cached.get("model", "cache")
            tracer.end_trace(ctx)
            await tracer.save_trace(ctx)

            return QueryResponse(
                answer=cached["answer"],
                sources=[
                    SourceChunk(**s) for s in cached.get("sources", [])
                ],
                model=cached.get("model", "cache"),
                cached=True,
                latency_ms=ctx.total_latency_ms,
                trace_id=ctx.trace_id,
            )

        # ============================================================
        # STEP 3: Embed the Question
        # ============================================================
        span = tracer.start_span(ctx, "embedding")
        embedder = self._get_embedder()
        query_embedding = list(embedder.embed([question]))[0]
        query_vector = query_embedding.tolist()
        tracer.end_span(span)

        # ============================================================
        # STEP 4: Retrieve Chunks from Qdrant
        # ============================================================
        span = tracer.start_span(ctx, "retrieval")
        chunks = await vector_repo.search(
            query_vector=query_vector,
            top_k=top_k,
            filter_document=filter_document,
        )
        ctx.chunks_retrieved = len(chunks)
        ctx.top_chunk_score = chunks[0]["score"] if chunks else 0.0
        tracer.end_span(span, chunks_found=len(chunks))

        # ============================================================
        # STEP 5: Rerank with Cross-Encoder
        # ============================================================
        if use_reranker and chunks:
            span = tracer.start_span(ctx, "reranking")
            chunks = self._rerank_chunks(question, chunks, top_n=settings.RERANK_TOP_K)
            ctx.chunks_after_rerank = len(chunks)
            tracer.end_span(span)
        else:
            ctx.chunks_after_rerank = len(chunks)

        # ============================================================
        # STEP 6: Check Context Relevance
        # ============================================================
        relevance = await self.guardrails.check_context_relevance(
            question, chunks
        )

        if not relevance["has_context"]:
            # No relevant context — don't hallucinate
            no_context_answer = (
                "I don't have enough information in the documents to answer "
                "this question. Please try rephrasing or upload relevant documents."
            )
            ctx.answer = no_context_answer
            tracer.end_trace(ctx)
            await tracer.save_trace(ctx)

            return QueryResponse(
                answer=no_context_answer,
                sources=[],
                model="none",
                cached=False,
                latency_ms=ctx.total_latency_ms,
                trace_id=ctx.trace_id,
            )

        # ============================================================
        # STEP 7: Select Prompt Version (A/B Test)
        # ============================================================
        prompts = await metadata_repo.list_prompts()
        template, prompt_version = self.prompt_registry.select_prompt(
            prompts, "rag_answer"
        )
        ctx.prompt_version = prompt_version

        # ============================================================
        # STEP 8: Format Prompt
        # ============================================================
        context_string = self.prompt_registry.build_context_string(chunks)
        formatted_prompt = self.prompt_registry.format_prompt(
            template=template,
            question=question,
            context=context_string,
        )

        # ============================================================
        # STEP 9: Route to LLM (with fallback)
        # ============================================================
        span = tracer.start_span(ctx, "generation")
        answer, model_used, gen_latency = await self.model_router.route(
            prompt=formatted_prompt,
            model_preference=model_preference,
        )
        ctx.model = model_used.value
        tracer.end_span(span, model=model_used.value)

        # ============================================================
        # STEP 10: Output Guardrails
        # ============================================================
        span = tracer.start_span(ctx, "guardrails_output")
        output_check = await self.guardrails.validate_output(answer)
        clean_answer = output_check["clean_answer"]
        ctx.output_flagged = output_check["flagged"]
        ctx.output_flags = output_check["flags"]
        tracer.end_span(span)

        # ============================================================
        # STEP 11: Calculate Cost
        # ============================================================
        # Estimate tokens (rough: 4 chars ≈ 1 token)
        tokens_in = len(formatted_prompt) // 4
        tokens_out = len(clean_answer) // 4
        ctx.tokens_in = tokens_in
        ctx.tokens_out = tokens_out

        cost = await cost_tracker.record_cost(
            model=model_used,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        ctx.cost_usd = cost

        # ============================================================
        # STEP 12: Cache Result + Save Trace
        # ============================================================
        sources = [
            {
                "text": c["text"][:200],
                "document_id": c["document_id"],
                "score": c["score"],
                "metadata": c.get("metadata", {}),
            }
            for c in chunks[:5]  # Cache top 5 sources only
        ]

        await semantic_cache.set(
            question=question,
            answer=clean_answer,
            sources=sources,
            model=model_used.value,
        )

        ctx.answer = clean_answer
        ctx.context_chunks = sources
        tracer.end_trace(ctx)
        await tracer.save_trace(ctx)

        # Log structured trace
        logger.info(f"Query completed: {tracer.to_log_dict(ctx)}")

        # ============================================================
        # RETURN RESPONSE
        # ============================================================
        return QueryResponse(
            answer=clean_answer,
            sources=[
                SourceChunk(
                    text=c["text"][:200],
                    document_id=c["document_id"],
                    score=c["score"],
                    metadata=c.get("metadata", {}),
                )
                for c in chunks[:5]
            ],
            model=model_used.value,
            cached=False,
            latency_ms=ctx.total_latency_ms,
            trace_id=ctx.trace_id,
        )

    # ----------------------------------------------------------
    # Reranking helper
    # ----------------------------------------------------------

    def _rerank_chunks(
        self,
        question: str,
        chunks: list[dict],
        top_n: int = 5,
    ) -> list[dict]:
        """Rerank chunks using cross-encoder for better relevance.

        Cross-encoder is more accurate than cosine similarity because it
        sees question + chunk TOGETHER (not separately embedded).

        Input:  10 chunks from vector search (rough ranking)
        Output: 5 chunks reranked by cross-encoder (precise ranking)
        """
        if not chunks:
            return []

        reranker = self._get_reranker()

        # Create pairs: [(question, chunk_text), ...]
        pairs = [(question, chunk["text"]) for chunk in chunks]

        # Score all pairs
        scores = reranker.predict(pairs)

        # Attach scores and sort
        for i, chunk in enumerate(chunks):
            chunk["rerank_score"] = float(scores[i])

        # Sort by rerank score (highest first) and take top N
        chunks.sort(key=lambda x: x["rerank_score"], reverse=True)
        return chunks[:top_n]
