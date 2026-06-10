# Project Structure

## Monorepo Layout

```
rag-llmops/
│
├── backend/                          # Python FastAPI (TIER 2)
│   ├── src/
│   │   ├── __init__.py
│   │   ├── app.py                   # FastAPI app factory
│   │   │
│   │   ├── api/                     # Controller layer (Routes)
│   │   │   ├── __init__.py
│   │   │   ├── dependencies.py      # Dependency injection setup
│   │   │   └── routes/
│   │   │       ├── __init__.py
│   │   │       ├── ingest.py        # POST /api/ingest
│   │   │       ├── query.py         # POST /api/query
│   │   │       ├── admin.py         # Prompt/model management
│   │   │       └── metrics.py       # Cost/trace/eval endpoints
│   │   │
│   │   ├── services/                # Business logic layer
│   │   │   ├── __init__.py
│   │   │   ├── ingest_service.py    # Document processing pipeline
│   │   │   ├── query_service.py     # RAG query orchestration
│   │   │   └── admin_service.py     # Prompt/model/eval management
│   │   │
│   │   ├── llmops/                  # LLMOps middleware (Custom)
│   │   │   ├── __init__.py
│   │   │   ├── guardrails.py        # Input/output validation
│   │   │   ├── model_router.py      # Multi-model routing + fallback
│   │   │   ├── prompt_registry.py   # Prompt versioning & A/B test
│   │   │   ├── semantic_cache.py    # Redis similarity cache
│   │   │   ├── tracer.py           # Request logging & observability
│   │   │   └── cost_tracker.py     # Token counting & budget
│   │   │
│   │   ├── repositories/           # Data access layer
│   │   │   ├── __init__.py
│   │   │   ├── vector_repo.py      # Qdrant operations
│   │   │   ├── metadata_repo.py    # PostgreSQL operations (SQLAlchemy)
│   │   │   └── cache_repo.py       # Redis operations
│   │   │
│   │   └── core/                   # Shared kernel
│   │       ├── __init__.py
│   │       ├── config.py           # Pydantic Settings (env vars)
│   │       ├── exceptions.py       # Custom exception classes
│   │       ├── models.py          # SQLAlchemy ORM models
│   │       └── schemas.py         # Pydantic request/response DTOs
│   │
│   ├── eval/                       # Evaluation pipeline
│   │   ├── __init__.py
│   │   ├── ragas_eval.py          # RAGAS metrics runner
│   │   ├── custom_evals.py        # Custom evaluation metrics
│   │   └── datasets/
│   │       └── test_qa.json       # Ground truth QA pairs
│   │
│   ├── migrations/                 # Alembic DB migrations
│   │   ├── env.py
│   │   └── versions/
│   │
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py            # Fixtures, test DB setup
│   │   ├── unit/
│   │   │   ├── test_guardrails.py
│   │   │   ├── test_model_router.py
│   │   │   ├── test_cache.py
│   │   │   └── test_ingestion.py
│   │   └── integration/
│   │       ├── test_query_flow.py
│   │       └── test_ingest_flow.py
│   │
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   └── .env.example
│
├── frontend/                        # React Vite (TIER 1)
│   ├── src/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   │
│   │   ├── pages/
│   │   │   ├── ChatPage.tsx        # Main RAG query interface
│   │   │   ├── DocumentsPage.tsx   # Upload & manage docs
│   │   │   ├── MetricsPage.tsx     # Cost, latency, quality charts
│   │   │   ├── PromptsPage.tsx     # Prompt versioning admin
│   │   │   └── TracesPage.tsx      # Request trace viewer
│   │   │
│   │   ├── components/
│   │   │   ├── chat/
│   │   │   │   ├── ChatInput.tsx
│   │   │   │   ├── ChatMessage.tsx
│   │   │   │   └── SourceCard.tsx
│   │   │   ├── metrics/
│   │   │   │   ├── CostChart.tsx
│   │   │   │   ├── LatencyChart.tsx
│   │   │   │   └── QualityChart.tsx
│   │   │   └── shared/
│   │   │       ├── Layout.tsx
│   │   │       ├── Sidebar.tsx
│   │   │       └── LoadingSpinner.tsx
│   │   │
│   │   ├── lib/
│   │   │   ├── api.ts             # Backend API client (fetch wrapper)
│   │   │   └── types.ts           # TypeScript interfaces
│   │   │
│   │   └── hooks/
│   │       ├── useQuery.ts
│   │       └── useMetrics.ts
│   │
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── tailwind.config.ts
│
├── infra/                           # Infrastructure (TIER 3)
│   ├── docker-compose.yml          # Local dev (all services)
│   ├── docker-compose.prod.yml     # Production overrides
│   ├── init-db/
│   │   └── init.sql               # PostgreSQL initial schema
│   └── terraform/
│       ├── main.tf                 # Provider config
│       ├── vpc.tf                  # Networking
│       ├── ec2.tf                  # Backend + Qdrant instance
│       ├── rds.tf                  # PostgreSQL
│       ├── elasticache.tf          # Redis
│       ├── s3.tf                   # Frontend + doc storage
│       ├── cloudfront.tf           # CDN
│       ├── iam.tf                  # Roles & policies
│       ├── variables.tf
│       ├── outputs.tf
│       └── environments/
│           ├── dev.tfvars
│           └── prod.tfvars
│
├── .github/
│   └── workflows/
│       ├── ci.yml                  # Lint + test on every push
│       ├── eval.yml                # Run RAGAS eval on PR
│       └── deploy.yml              # Build + deploy to AWS
│
├── docs/                            # Documentation (grows over time)
│   ├── 01-architecture-overview.md
│   ├── 02-tech-stack.md
│   ├── 03-project-structure.md     # (this file)
│   ├── 04-api-reference.md         # (added when API is built)
│   ├── 05-llmops-guide.md          # (added when LLMOps is built)
│   ├── 06-deployment-guide.md      # (added when deployed)
│   └── 07-evaluation-results.md    # (added after eval runs)
│
├── scripts/
│   ├── seed_prompts.py             # Seed initial prompt versions
│   ├── run_eval.py                 # CLI to run evaluations
│   └── setup_local.sh             # One-command local setup
│
├── .env.example
├── Makefile                         # Common commands
├── .gitignore
└── README.md
```

---

## Layer Responsibilities

### API Layer (`api/routes/`)
- Parse HTTP requests
- Validate input (Pydantic schemas)
- Call appropriate service
- Return HTTP response
- **NO business logic here**

### Service Layer (`services/`)
- Orchestrate business workflows
- Call LLMOps middleware components
- Call repositories for data access
- Handle errors and edge cases
- **Core logic lives here**

### LLMOps Layer (`llmops/`)
- Cross-cutting concerns
- Called BY services, not by routes directly
- Each component is independent and testable
- Can be toggled on/off via config

### Repository Layer (`repositories/`)
- Raw database operations
- SQL queries, vector operations, cache operations
- **NO business logic, just data access**
- Returns domain objects, not raw DB rows

### Core (`core/`)
- Shared across all layers
- Config, exceptions, models, schemas
- No dependencies on other layers
