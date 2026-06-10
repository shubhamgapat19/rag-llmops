# Code Decisions & Explanations

This document explains WHY certain patterns and design choices were made in the codebase. Refer here when revisiting the project.

---

## 1. Custom Exceptions (`core/exceptions.py`)

### Why not just use Python's built-in exceptions?

Built-in exceptions (ValueError, KeyError, etc.) don't carry:
- HTTP status code mapping
- Machine-readable error codes (for frontend parsing)
- Consistent error response format

### Architecture Pattern: Exception Hierarchy

```
AppException (base)
├── ValidationError          → 400
├── UnauthorizedError        → 401
├── NotFoundError            → 404
│   └── PromptNotFoundError  → 404 (specialized)
├── DuplicateError           → 409
├── FileTooLargeError        → 413
├── RateLimitError           → 429
├── ServiceUnavailableError  → 503
│   └── AllModelsDownError   → 503 (specialized)
└── GuardrailError           → 400
```

### Why this hierarchy?

1. **Single base class (`AppException`)** — The API error handler catches ONE type and handles all app errors uniformly. No scattered try/except everywhere.

2. **Each exception carries a `code` string** — Frontend can parse `"GUARDRAIL_BLOCKED"` and show specific UI (not just "something went wrong").

3. **Inheritance for specialization** — `PromptNotFoundError` extends `NotFoundError` so you can catch broadly (all 404s) or specifically (just missing prompts).

### How it's used in practice:

```python
# In service layer — just raise, don't worry about HTTP
class QueryService:
    async def query(self, question: str):
        if len(question) > 1000:
            raise ValidationError("Question exceeds 1000 character limit")
        
        if self.guardrails.has_injection(question):
            raise GuardrailError("Prompt injection detected")
        
        model = self.router.select()
        if not model:
            raise AllModelsDownError()

# In API layer — one handler catches everything
@app.exception_handler(AppException)
async def handle_app_error(request, exc):
    status_map = {
        "VALIDATION_ERROR": 400,
        "UNAUTHORIZED": 401,
        "NOT_FOUND": 404,
        "DUPLICATE": 409,
        "FILE_TOO_LARGE": 413,
        "RATE_LIMITED": 429,
        "GUARDRAIL_BLOCKED": 400,
        "SERVICE_UNAVAILABLE": 503,
    }
    return JSONResponse(
        status_code=status_map.get(exc.code, 500),
        content={"error": {"code": exc.code, "message": exc.message}}
    )
```

### Benefits:
- **Services stay clean** — no HTTP logic, just `raise`
- **API stays clean** — one error handler, not 20 try/except blocks
- **Frontend gets structured errors** — can show specific UI per error code
- **Easy to add new errors** — just create new class, extends AppException
- **Testable** — assert that service raises specific exception

### Industry pattern name:
This is called **"Application Exception Hierarchy"** or **"Domain Exception Pattern"** — used in Spring Boot (Java), NestJS (TypeScript), and production Python services.

---

## 2. Repository Pattern (`repositories/`)

### Why separate repos for each database?

```
vector_repo.py   → Qdrant only
metadata_repo.py → PostgreSQL only
cache_repo.py    → Redis only
```

**Rule: Each repo knows ONE database. Nothing else.**

### Why not put DB calls directly in services?

```python
# BAD: Service knows about Qdrant internals
class QueryService:
    async def query(self):
        results = await self.qdrant.search(
            collection_name="documents",
            query_vector=vector,
            limit=10,
            query_filter=Filter(must=[FieldCondition(...)])
        )

# GOOD: Service calls a clean interface
class QueryService:
    async def query(self):
        results = await self.vector_repo.search(query_vector, top_k=10)
```

**Benefits:**
- **Swap databases without changing services** — replace Qdrant with Pinecone? Change ONE file
- **Testable** — mock the repo in tests, never need a real DB running
- **Single Responsibility** — repo handles connection/query details, service handles business logic

### Industry pattern name:
**"Repository Pattern"** — from Domain-Driven Design (DDD). Used in every enterprise backend (Spring, .NET, NestJS).

---

## 3. Dependency Injection via `__init__` (not global imports)

### Why pass `client` to repo constructors?

```python
# We do this:
class VectorRepo:
    def __init__(self, client: AsyncQdrantClient):  # ← Injected
        self.client = client

# NOT this:
class VectorRepo:
    def __init__(self):
        self.client = AsyncQdrantClient(url="localhost:6333")  # ← Hardcoded
```

**Reasons:**
1. **Testing** — pass a mock client in tests (no real Qdrant needed)
2. **Configuration** — client is created once in `database.py` with settings, reused everywhere
3. **Lifecycle** — connection pool created at startup, closed at shutdown (not per-request)

### Same pattern in all layers:
```
database.py creates clients (once)
    → Services receive repos (per request)
        → Repos receive clients (injected)
```

---

## 4. Thin Routes, Fat Services

### Why routes have ZERO business logic:

```python
# Route does 3 things ONLY:
@router.post("/query")
async def query(request: QueryRequest):        # 1. Validate input (Pydantic)
    service = QueryService()
    result = await service.query(...)          # 2. Call service
    return result                              # 3. Return response
```

**Why not put logic in routes?**
- Routes change when HTTP spec changes (new headers, auth)
- Services change when business logic changes (new RAG step)
- They change for DIFFERENT reasons → separate them

**The test:**
> "Can I call QueryService from a CLI tool, a background job, AND an API route?"
> 
> If yes → logic is in the right place (service).
> If no → you put HTTP-specific logic in the service (wrong).

---

## 5. Custom Tracer vs LangSmith

### Why we built our own tracing:

| Factor | LangSmith | Custom Tracer |
|--------|-----------|---------------|
| Cost | Free 5K traces/month, then $39+ | Free (PostgreSQL) |
| Data ownership | LangChain's servers | Our own database |
| Custom fields | Fixed schema | Guardrail flags, cache hits, A/B prompt version |
| Portfolio value | "I configured a tool" | "I built observability" |
| Vendor lock-in | Tied to LangChain | Works with any framework |

### What our tracer captures that LangSmith doesn't:
- **Cache hit/miss** — was this query served from cache?
- **Model fallback** — did we use Groq because Gemini was down?
- **Guardrail flags** — was input/output flagged?
- **Prompt version** — which A/B variant generated this answer?
- **Per-request cost** — exact USD cost of this query

### When TO use LangSmith:
- At a company that pays for it
- When you need team collaboration features
- When eval pipelines are more important than custom tracing

---

## 6. Semantic Cache — Two-Layer Strategy

### Why not just Redis exact-match?

```
"What is RAG?"       → Redis key: md5("what is rag?") → HIT ✅
"Explain RAG to me"  → Redis key: md5("explain rag to me") → MISS ❌
                       But it's the SAME question!
```

### Our approach: Exact match THEN embedding similarity

```
Layer 1: Redis exact match (0ms, cheapest)
Layer 2: Cosine similarity on cached embeddings (5ms)
  "explain rag" ≈ "what is rag?" → cosine 0.97 > threshold 0.95 → HIT
```

### Why threshold = 0.95?
- 1.00 = identical text
- 0.95 = same intent, different wording (safe to reuse answer)
- 0.80 = related but different question (unsafe, would give wrong answer)

### Cost impact:
If 40% of questions are rephrased repeats → 40% fewer LLM calls → 40% cost savings.

---

## 7. Circuit Breaker in Model Router

### Problem: What happens when Gemini is down?

Without circuit breaker:
```
Request 1 → Try Gemini → 30s timeout → fail → try Groq (user waited 30s!)
Request 2 → Try Gemini → 30s timeout → fail → try Groq (another 30s!)
Request 3 → Same thing... (every user waits 30s for a dead service)
```

With circuit breaker:
```
Request 1 → Try Gemini → fail (failure_count: 1)
Request 2 → Try Gemini → fail (failure_count: 2)
Request 3 → Try Gemini → fail (failure_count: 3) → CIRCUIT OPEN
Request 4 → Skip Gemini entirely → Groq instantly (0ms wasted!)
...60 seconds later...
Request N → Try Gemini again (half-open) → success? → CIRCUIT CLOSED
```

### State machine:
```
CLOSED → failures < 3 → keep trying
OPEN   → failures ≥ 3 → skip for 60 seconds
HALF-OPEN → after 60s → try one request
  → success → back to CLOSED
  → failure → back to OPEN
```

---

## 8. Reranker — Why Two-Stage Retrieval

### Problem: Vector search has false positives

```
Query: "What are the benefits of RAG?"

Vector search returns 10 chunks:
  ✅ Chunk 1: "RAG improves accuracy by grounding answers..."  score 0.89
  ✅ Chunk 2: "Benefits include reduced hallucination..."       score 0.85
  ❌ Chunk 3: "The RAG architecture was first published..."     score 0.82 (about history, not benefits!)
  ❌ Chunk 4: "Other retrieval methods include BM25..."         score 0.79 (wrong topic entirely)
```

Cosine similarity matches keywords but doesn't understand question INTENT.

### Cross-encoder sees question + chunk TOGETHER:

```
Input to reranker: ("What are benefits of RAG?", "RAG improves accuracy...")
  → Score: 0.95 ✅ (directly answers the question)

Input to reranker: ("What are benefits of RAG?", "The RAG architecture was first published...")
  → Score: 0.31 ❌ (related but doesn't answer the question)
```

### Why not ONLY use cross-encoder?
- Cross-encoder is O(n) — must compare query against EVERY chunk in DB
- Vector search is O(log n) — uses ANN index, handles millions of chunks
- Solution: Vector search narrows to 10 candidates → cross-encoder picks best 5

---

## 9. App Factory Pattern (`app.py`)

### Why `create_app()` instead of a global `app` variable?

```python
# We do:
def create_app() -> FastAPI:
    app = FastAPI(...)
    app.include_router(...)
    return app

# Not:
app = FastAPI()  # Global variable — created on import
```

**Benefits:**
- **Testing** — create a fresh app per test (no shared state between tests)
- **Configuration** — pass different settings (test config vs prod config)
- **Multiple instances** — could run 2 different configs in same process (rare but possible)

### Industry name:
**"Application Factory"** — common in Flask, FastAPI, Express. Every framework tutorial recommends this.

---

## (More sections will be added as we build more files)
