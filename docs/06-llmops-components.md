# LLMOps Components

## Overview

The LLMOps layer sits between the Service layer and the actual LLM calls. Every request passes through these components for production-grade reliability.

```
Service Layer
     │
     ▼
┌─────────────────────────────────────────────────┐
│              LLMOPS MIDDLEWARE                    │
│                                                 │
│  ┌───────────┐  ┌──────────────┐  ┌─────────┐ │
│  │Guardrails │→ │Semantic Cache│→ │Prompt    │ │
│  │(input)    │  │(check)       │  │Registry  │ │
│  └───────────┘  └──────────────┘  └─────────┘ │
│        │                                │       │
│        ▼                                ▼       │
│  ┌───────────┐  ┌──────────────┐  ┌─────────┐ │
│  │Model      │→ │Cost Tracker  │→ │Tracer    │ │
│  │Router     │  │              │  │          │ │
│  └───────────┘  └──────────────┘  └─────────┘ │
│        │                                │       │
│        ▼                                ▼       │
│  ┌───────────┐  ┌──────────────┐              │
│  │Guardrails │→ │Semantic Cache│              │
│  │(output)   │  │(store)       │              │
│  └───────────┘  └──────────────┘              │
│                                                 │
└─────────────────────────────────────────────────┘
     │
     ▼
  Response
```

---

## 1. Guardrails

### Purpose
Protect against malicious inputs and low-quality outputs.

### Input Guardrails
| Check | How | Action |
|-------|-----|--------|
| Prompt Injection | Regex + keyword patterns | Block request |
| PII Detection | Regex (email, phone, SSN, credit card) | Redact or block |
| Length Limit | Max 1000 characters | Reject |
| Language Check | Detect non-English (optional) | Warn |
| Empty/Gibberish | Min length + entropy check | Reject |

### Output Guardrails
| Check | How | Action |
|-------|-----|--------|
| PII in Response | Same regex as input | Redact |
| Hallucination Flag | Check if answer uses "I think", "probably" without context support | Flag in trace |
| Response Length | Min 10 chars, Max 2000 chars | Regenerate or truncate |
| Refusal Detection | Detect "I cannot", "I don't have" patterns | Pass through (valid refusal) |

### Configuration
```python
GUARDRAILS_CONFIG = {
    "input": {
        "max_length": 1000,
        "min_length": 3,
        "block_injections": True,
        "redact_pii": True,
    },
    "output": {
        "max_length": 2000,
        "check_hallucination": True,
        "redact_pii": True,
    }
}
```

---

## 2. Model Router

### Purpose
Route LLM requests to optimal model based on health, cost, and latency.

### Routing Strategy
```
┌─────────────────────────────────────────┐
│         MODEL ROUTING LOGIC              │
│                                         │
│  1. Check primary (Gemini) health       │
│     └── Healthy? → Use Gemini           │
│     └── Down/Rate-limited?              │
│              │                           │
│  2. Check fallback 1 (Groq) health      │
│     └── Healthy? → Use Groq             │
│     └── Down/Rate-limited?              │
│              │                           │
│  3. Use local (Ollama)                  │
│     └── Always available                │
│                                         │
└─────────────────────────────────────────┘
```

### Health Check Logic
- Track last N responses per model
- If error_rate > 50% in last 5 min → mark unhealthy
- If latency > 10s average → mark degraded
- Auto-recover after 60s cooldown

### Configuration
```python
MODELS = {
    "gemini-2.0-flash": {
        "provider": "google",
        "priority": 1,
        "rate_limit_rpm": 10,
        "timeout_ms": 30000,
        "cost_per_1k_input": 0,
        "cost_per_1k_output": 0,
    },
    "llama-3-70b": {
        "provider": "groq",
        "priority": 2,
        "rate_limit_rpm": 30,
        "timeout_ms": 10000,
        "cost_per_1k_input": 0,
        "cost_per_1k_output": 0,
    },
    "llama-3-8b": {
        "provider": "ollama",
        "priority": 3,
        "rate_limit_rpm": 999,
        "timeout_ms": 60000,
        "cost_per_1k_input": 0,
        "cost_per_1k_output": 0,
    },
}
```

---

## 3. Prompt Registry

### Purpose
Version-control prompts, A/B test, and rollback if quality drops.

### Features
| Feature | Description |
|---------|-------------|
| Versioning | Each prompt has name + version (e.g., "rag_answer" v1, v2, v3) |
| Activation | Only one active version per name (or multiple with weights for A/B) |
| A/B Testing | Split traffic between versions based on weight (0.0–1.0) |
| Rollback | Deactivate bad version, re-activate previous |
| Variables | Track expected template variables for validation |

### Selection Logic
```python
def get_prompt(name: str) -> str:
    active_prompts = db.get_active_prompts(name)
    
    if len(active_prompts) == 1:
        return active_prompts[0]
    
    # A/B test: weighted random selection
    weights = [p.traffic_weight for p in active_prompts]
    selected = random.choices(active_prompts, weights=weights, k=1)[0]
    return selected
```

---

## 4. Semantic Cache

### Purpose
Cache similar questions to avoid redundant LLM calls (save cost + reduce latency).

### How It Works
```
1. Embed incoming question (BGE-base)
2. Search Redis for similar cached embeddings
3. If similarity > threshold (0.95) → return cached answer
4. If miss → run full pipeline → cache result
```

### Cache Strategy
| Config | Value | Reasoning |
|--------|-------|-----------|
| Similarity threshold | 0.95 | High = fewer false cache hits |
| TTL | 3600s (1 hour) | Prevents stale answers |
| Max cache size | 10,000 entries | Bounded memory |
| Embedding store | Redis (as float array) | Fast lookup |

### Cache Key Design
```
Key:   cache:v1:{hash_of_embedding}
Value: {
    "question": "original question",
    "answer": "cached answer",
    "sources": [...],
    "model_used": "gemini-2.0-flash",
    "cached_at": "2026-06-04T10:00:00Z"
}
TTL: 3600
```

---

## 5. Tracer

### Purpose
Log every request end-to-end for observability, debugging, and analytics.

### What Gets Traced
| Field | Description |
|-------|-------------|
| trace_id | Unique request ID |
| question | User input |
| answer | LLM output |
| model_used | Which model responded |
| prompt_version | Which prompt was used |
| chunks_retrieved | Number of chunks from vector search |
| chunks_used | After reranking |
| retrieval_scores | Per-chunk relevance scores |
| latency_ms | End-to-end time |
| input_tokens | Prompt tokens |
| output_tokens | Completion tokens |
| cost_usd | Calculated cost |
| cache_hit | Was it served from cache? |
| guardrail_triggered | Any guardrails fired? |

### Storage
- Written to PostgreSQL `traces` table
- Async write (don't block response)
- Retained for 30 days (configurable)

---

## 6. Cost Tracker

### Purpose
Track token usage and cost per request, per model, per day.

### Tracking Logic
```python
def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """All models are free, but track as if paying for future migration."""
    pricing = MODEL_PRICING[model]
    cost = (
        (input_tokens / 1000) * pricing["input_per_1k"]
        + (output_tokens / 1000) * pricing["output_per_1k"]
    )
    return cost
```

### Dashboard Metrics
- Total cost today / this week / this month
- Cost per model breakdown
- Average cost per query
- Budget alerts (configurable threshold)
- Cost savings from cache hits

---

## Component Interaction (Full Query)

```python
# Simplified flow in QueryService

async def query(self, question: str) -> QueryResponse:
    # 1. Input guardrails
    validated = self.guardrails.validate_input(question)
    if validated.blocked:
        raise GuardrailError(validated.reason)
    
    # 2. Check semantic cache
    cached = await self.cache.get(question)
    if cached:
        self.tracer.log(question, cached, cache_hit=True)
        return cached
    
    # 3. Get active prompt
    prompt = self.prompt_registry.get("rag_answer")
    
    # 4. Retrieve chunks
    chunks = await self.vector_repo.hybrid_search(question, top_k=10)
    
    # 5. Rerank
    reranked = self.reranker.rerank(question, chunks, top_k=3)
    
    # 6. Select model
    model = self.model_router.select()
    
    # 7. Generate
    answer, usage = await model.generate(prompt, question, reranked)
    
    # 8. Output guardrails
    validated_output = self.guardrails.validate_output(answer)
    
    # 9. Track cost
    cost = self.cost_tracker.track(model, usage)
    
    # 10. Trace (async, non-blocking)
    self.tracer.log(question, answer, model, chunks, usage, cost)
    
    # 11. Cache result
    await self.cache.set(question, answer)
    
    return QueryResponse(answer=answer, sources=reranked)
```
