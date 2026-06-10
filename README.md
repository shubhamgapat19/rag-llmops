# RAG + LLMOps Production System

A production-grade Retrieval Augmented Generation system with full LLMOps capabilities. Built to demonstrate enterprise-level AI engineering practices.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                     │
│  React Dashboard │ FastAPI Routes │ Swagger Docs         │
├─────────────────────────────────────────────────────────┤
│                    APPLICATION LAYER                      │
│  Services │ LLMOps (6 components) │ Repositories         │
├─────────────────────────────────────────────────────────┤
│                       DATA LAYER                         │
│  PostgreSQL │ Qdrant (Vectors) │ Redis (Cache)           │
└─────────────────────────────────────────────────────────┘
```

## LLMOps Components

| Component | Purpose |
|-----------|---------|
| **Guardrails** | Input/output validation, prompt injection detection, PII redaction |
| **Model Router** | Intelligent fallback (Gemini → Groq → Ollama) with circuit breaker |
| **Prompt Registry** | Versioned prompts with A/B testing by traffic weight |
| **Semantic Cache** | Embedding-based cache saves 40%+ LLM costs |
| **Tracer** | Full request observability with span-level latency breakdown |
| **Cost Tracker** | Per-request cost calculation, daily budget alerts |

## Tech Stack

- **Backend**: Python 3.11, FastAPI (async)
- **LLM**: Gemini 2.0 Flash, Groq Llama 3 70B, Ollama Llama 3 8B
- **Embeddings**: BAAI/bge-base-en-v1.5 (local, free, 768-dim)
- **Reranker**: cross-encoder/ms-marco-MiniLM-L-6-v2 (local, free)
- **Vector DB**: Qdrant
- **Metadata DB**: PostgreSQL (async SQLAlchemy + Alembic)
- **Cache**: Redis (semantic cache + rate limiting)
- **Frontend**: React + Vite + TailwindCSS
- **Infra**: Docker Compose, AWS (EC2 + RDS + S3), Terraform

## Quick Start

```bash
# 1. Clone and navigate
cd rag-llmops

# 2. Start infrastructure
docker-compose up -d postgres redis qdrant

# 3. Setup backend
cd backend
cp .env.example .env
# Edit .env with your API keys

pip install -e .
alembic upgrade head
uvicorn main:app --reload

# 4. Open browser
# API Docs: http://localhost:8000/docs
# Health:   http://localhost:8000/health
```

## Project Structure

```
backend/
├── main.py                 # Entry point
├── src/
│   ├── app.py              # FastAPI factory + middleware + error handlers
│   ├── core/               # Config, models, schemas, DB connections
│   ├── api/                # Routes (thin) + dependencies (auth)
│   ├── services/           # Business logic orchestration
│   ├── llmops/             # 6 LLMOps components
│   └── repositories/       # Data access (Qdrant, PostgreSQL, Redis)
├── migrations/             # Alembic DB migrations
├── tests/                  # Unit + integration tests
└── eval/                   # RAG evaluation pipeline
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/query` | Ask a question (full RAG pipeline) |
| POST | `/api/ingest` | Upload a document |
| GET | `/api/documents` | List documents |
| DELETE | `/api/documents/:id` | Delete a document |
| GET | `/api/admin/prompts` | List prompt versions |
| POST | `/api/admin/prompts` | Create new prompt |
| PUT | `/api/admin/prompts/:id/activate` | Activate prompt |
| GET | `/api/admin/models/status` | Model health info |
| GET | `/api/metrics/overview` | Dashboard metrics |
| GET | `/api/metrics/traces` | Request traces |
| GET | `/api/metrics/cost` | Cost breakdown |

## Running Tests

```bash
cd backend
pytest tests/unit -v
pytest tests/integration -v
```

## Running Evaluation

```bash
cd backend
python -m eval.run_eval --dataset default --samples 20
```

## Environment Variables

See `backend/.env.example` for all configuration options.

## License

MIT
