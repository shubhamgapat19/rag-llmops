# Architecture Overview

## Project: Production RAG System with LLMOps

A production-grade Retrieval-Augmented Generation system with full LLMOps capabilities — model routing, semantic caching, guardrails, observability, cost tracking, and evaluation pipeline.

---

## System Architecture (3-Tier)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    TIER 1: PRESENTATION LAYER                            │
│                        (Frontend - React Vite)                           │
│                                                                         │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐       │
│  │  Chat UI   │  │  Admin     │  │ Metrics    │  │  Document  │       │
│  │  (Query)   │  │  Panel     │  │ Dashboard  │  │  Manager   │       │
│  └────────────┘  └────────────┘  └────────────┘  └────────────┘       │
│                                                                         │
│  Tech: React 18, Vite, TailwindCSS, Recharts                           │
│  Deploy: AWS S3 + CloudFront                                            │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  │ REST API
                                  │
┌─────────────────────────────────▼───────────────────────────────────────┐
│                    TIER 2: APPLICATION LAYER                             │
│                    (Backend - Python FastAPI)                            │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    API LAYER (Routes)                             │   │
│  │  • Rate Limiting  • API Key Auth  • Request Validation           │   │
│  └─────────────────────────────┬───────────────────────────────────┘   │
│                                │                                        │
│  ┌─────────────────────────────▼───────────────────────────────────┐   │
│  │                   SERVICE LAYER (Business Logic)                   │   │
│  │                                                                   │   │
│  │  IngestService  │  QueryService  │  AdminService                  │   │
│  └───────────────────────────────────────────────────────────────────┘   │
│                                │                                        │
│  ┌─────────────────────────────▼───────────────────────────────────┐   │
│  │                   LLMOPS MIDDLEWARE                               │   │
│  │                                                                   │   │
│  │  Guardrails │ Model Router │ Semantic Cache │ Prompt Registry     │   │
│  │  Tracer     │ Cost Tracker │ Eval Pipeline                       │   │
│  └───────────────────────────────────────────────────────────────────┘   │
│                                │                                        │
│  ┌─────────────────────────────▼───────────────────────────────────┐   │
│  │                   REPOSITORY LAYER (Data Access)                   │   │
│  │                                                                   │   │
│  │  VectorRepo (Qdrant) │ MetadataRepo (PostgreSQL) │ CacheRepo     │   │
│  └───────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  Deploy: AWS EC2 t2.micro (Docker Compose)                              │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼───────────────────────────────────────┐
│                    TIER 3: DATA LAYER                                    │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────┐  ┌──────────────┐   │
│  │   Qdrant     │  │  PostgreSQL  │  │  Redis   │  │  S3          │   │
│  │  (Vectors)   │  │  (Metadata)  │  │  (Cache) │  │  (Documents) │   │
│  └──────────────┘  └──────────────┘  └──────────┘  └──────────────┘   │
│                                                                         │
│  Deploy: Qdrant on EC2 Docker │ RDS Free Tier │ ElastiCache Free Tier  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Design Principles

| Principle | Implementation |
|-----------|---------------|
| 3-Tier Architecture | Frontend → Backend → Data (strict separation) |
| Separation of Concerns | Routes ≠ Services ≠ Repositories |
| Repository Pattern | All DB access through repo classes |
| Dependency Injection | FastAPI `Depends()` for service/repo injection |
| DTO Pattern | Request/Response schemas separate from domain models |
| Single Responsibility | Each module has one job |
| 12-Factor App | Config via env vars, stateless backend |
| CQRS (light) | Ingest path separate from Query path |

---

## Request Flow

### Query Path
```
User Question
     │
     ▼
[API Route: /query]
     │
     ▼
[QueryService]
     ├── Guardrails: Validate Input (PII, injection, length)
     ├── Semantic Cache: Check Redis (return if hit)
     ├── Prompt Registry: Get active prompt version
     ├── VectorRepo: Hybrid search (vector + keyword)
     ├── Reranker: Cross-encoder re-score
     ├── Model Router: Select LLM (Gemini → Groq → Ollama)
     ├── LLM Generate: Call selected model
     ├── Guardrails: Validate Output (hallucination check)
     ├── Tracer: Log request (latency, tokens, cost, scores)
     ├── Cache: Store result in Redis
     └── Return Response
```

### Ingest Path
```
Upload Document
     │
     ▼
[API Route: /ingest]
     │
     ▼
[IngestService]
     ├── Validate file type & size
     ├── Store raw file (S3 / local)
     ├── Load document (LangChain loaders)
     ├── Chunk (recursive text splitter)
     ├── Embed (BGE-base, local FastEmbed)
     ├── Store vectors (Qdrant)
     ├── Store metadata (PostgreSQL)
     └── Return ingestion stats
```
