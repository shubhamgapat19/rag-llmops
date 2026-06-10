# API Reference

## Base URL
- Local: `http://localhost:8000/api`
- Production: `https://api.your-domain.com/api`

---

## Authentication
All endpoints require `X-API-Key` header (except `/health`).

---

## Endpoints

### Health

#### `GET /health`
System health check.

**Response:**
```json
{
  "status": "healthy",
  "services": {
    "qdrant": "connected",
    "postgresql": "connected",
    "redis": "connected"
  },
  "documents_count": 150,
  "uptime_seconds": 3600
}
```

---

### Ingest

#### `POST /api/ingest`
Upload and process a document.

**Request:** `multipart/form-data`
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| file | File | Yes | PDF, DOCX, TXT, or MD file |
| chunk_strategy | string | No | "recursive" (default) or "semantic" |
| chunk_size | integer | No | Default: 512 |
| chunk_overlap | integer | No | Default: 50 |

**Response: 201**
```json
{
  "document_id": "uuid-here",
  "filename": "research_paper.pdf",
  "status": "ready",
  "chunks_created": 45,
  "processing_time_ms": 2300
}
```

**Errors:** 400 (unsupported type), 413 (file too large), 409 (duplicate hash)

---

#### `GET /api/documents`
List all ingested documents.

**Query Params:**
| Param | Type | Default | Description |
|-------|------|---------|-------------|
| page | int | 1 | Page number |
| limit | int | 20 | Items per page |
| status | string | - | Filter: processing, ready, failed |

**Response: 200**
```json
{
  "documents": [
    {
      "id": "uuid",
      "filename": "paper.pdf",
      "file_type": ".pdf",
      "chunks_count": 45,
      "status": "ready",
      "uploaded_at": "2026-06-04T10:00:00Z"
    }
  ],
  "total": 12,
  "page": 1,
  "pages": 1
}
```

---

#### `DELETE /api/documents/{document_id}`
Delete a document and its vectors.

**Response: 200**
```json
{
  "message": "Document deleted",
  "chunks_removed": 45
}
```

---

### Query

#### `POST /api/query`
Ask a question using RAG pipeline.

**Request:**
```json
{
  "question": "What are the key findings of the study?",
  "top_k": 5,
  "use_reranker": true,
  "filter_document": "specific_doc.pdf",
  "model_preference": "auto"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| question | string | Yes | User's question (max 1000 chars) |
| top_k | integer | No | Number of chunks to retrieve (default: 5) |
| use_reranker | boolean | No | Enable cross-encoder reranking (default: true) |
| filter_document | string | No | Filter to specific document |
| model_preference | string | No | "auto", "gemini", "groq", "ollama" |

**Response: 200**
```json
{
  "answer": "The key findings indicate that...",
  "sources": [
    {
      "text": "Chunk content here...",
      "document": "research_paper.pdf",
      "score": 0.923,
      "chunk_index": 12
    }
  ],
  "metadata": {
    "model_used": "gemini-2.0-flash",
    "latency_ms": 1250,
    "tokens_used": 890,
    "cache_hit": false,
    "trace_id": "uuid"
  }
}
```

**Errors:** 400 (empty question), 422 (validation), 503 (all models down)

---

### Admin — Prompts

#### `GET /api/admin/prompts`
List all prompt versions.

#### `POST /api/admin/prompts`
Create a new prompt version.

**Request:**
```json
{
  "name": "rag_answer",
  "template": "You are a helpful assistant...\n\nContext:\n{context}\n\nQuestion: {question}",
  "description": "Main RAG prompt v3 - more concise",
  "variables": ["context", "question"]
}
```

#### `PUT /api/admin/prompts/{id}/activate`
Activate a prompt version (deactivates others with same name).

#### `PUT /api/admin/prompts/{id}/weight`
Set A/B traffic weight.

**Request:**
```json
{
  "weight": 0.3
}
```

---

### Admin — Models

#### `GET /api/admin/models/status`
Get all model health and routing info.

**Response:**
```json
{
  "models": [
    {
      "name": "gemini-2.0-flash",
      "provider": "google",
      "status": "healthy",
      "priority": 1,
      "avg_latency_ms": 800,
      "requests_today": 250,
      "error_rate": 0.02
    },
    {
      "name": "llama-3-70b",
      "provider": "groq",
      "status": "healthy",
      "priority": 2,
      "avg_latency_ms": 400,
      "requests_today": 15,
      "error_rate": 0.0
    }
  ],
  "active_model": "gemini-2.0-flash"
}
```

---

### Metrics

#### `GET /api/metrics/overview`
Dashboard overview metrics.

**Query Params:** `days` (default: 7)

**Response:**
```json
{
  "period_days": 7,
  "total_queries": 1250,
  "total_cost_usd": 0.045,
  "avg_latency_ms": 1100,
  "p95_latency_ms": 2500,
  "cache_hit_rate": 0.32,
  "guardrail_trigger_rate": 0.05,
  "models_usage": {
    "gemini-2.0-flash": 1100,
    "llama-3-70b": 130,
    "llama-3-8b": 20
  }
}
```

#### `GET /api/metrics/traces`
Get recent request traces.

**Query Params:** `page`, `limit`, `model`, `cache_hit`, `from_date`, `to_date`

#### `GET /api/metrics/cost`
Daily cost breakdown.

---

### Evaluation

#### `POST /api/eval/run`
Trigger an evaluation run.

**Request:**
```json
{
  "dataset": "default",
  "prompt_version": "rag_answer_v3",
  "model": "gemini-2.0-flash",
  "num_samples": 20
}
```

#### `GET /api/eval/results`
List evaluation results.

**Response:**
```json
{
  "runs": [
    {
      "id": "uuid",
      "prompt_version": "rag_answer_v3",
      "model": "gemini-2.0-flash",
      "metrics": {
        "faithfulness": 0.89,
        "answer_relevancy": 0.92,
        "context_precision": 0.85,
        "context_recall": 0.78
      },
      "created_at": "2026-06-04T10:00:00Z"
    }
  ]
}
```

---

## Error Response Format

All errors follow this structure:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Question cannot be empty",
    "details": {}
  }
}
```

### Error Codes
| Code | HTTP Status | Description |
|------|-------------|-------------|
| VALIDATION_ERROR | 400/422 | Invalid input |
| UNAUTHORIZED | 401 | Missing/invalid API key |
| NOT_FOUND | 404 | Resource not found |
| DUPLICATE | 409 | Document already ingested |
| FILE_TOO_LARGE | 413 | Exceeds size limit (10MB) |
| RATE_LIMITED | 429 | Too many requests |
| SERVICE_UNAVAILABLE | 503 | All LLM models down |
| INTERNAL_ERROR | 500 | Unexpected server error |
