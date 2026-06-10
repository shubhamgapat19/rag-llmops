# Tech Stack

## Summary

| Layer | Technology | Version | Justification |
|-------|-----------|---------|---------------|
| Frontend | React + Vite | 18.x | Fast build, lightweight, industry standard |
| Styling | TailwindCSS | 3.x | Rapid UI development |
| Backend | FastAPI | 0.111+ | Async, auto-docs, Pydantic validation |
| LLM Framework | LangChain | 0.2+ | Industry standard, on every JD |
| Vector DB | Qdrant | 1.9+ | Production-grade, filtering, free |
| Metadata DB | PostgreSQL | 16 | Industry standard, ACID, JSON support |
| Cache | Redis | 7.x | Semantic cache + rate limiting |
| Containerization | Docker | 24+ | Standard deployment unit |
| Orchestration | Docker Compose | 2.x | Multi-service local dev |
| IaC | Terraform | 1.7+ | AWS resource management |
| CI/CD | GitHub Actions | - | Free, integrated with repo |
| Cloud | AWS (Free Tier) | - | EC2, RDS, ElastiCache, S3, CloudFront |

---

## Models (All Free)

| Purpose | Model | Provider | Runs | Cost |
|---------|-------|----------|------|------|
| LLM (Primary) | Gemini 2.0 Flash | Google AI Studio | API | $0 (free tier) |
| LLM (Fallback 1) | Llama 3 70B | Groq | API | $0 (free tier) |
| LLM (Fallback 2) | Llama 3 8B | Ollama | Local | $0 |
| Embeddings | BAAI/bge-base-en-v1.5 | FastEmbed | Local | $0 |
| Reranker | ms-marco-MiniLM-L-6-v2 | sentence-transformers | Local | $0 |

### Model Rate Limits (Free Tier)

| Model | Requests/min | Tokens/day | Notes |
|-------|-------------|-----------|-------|
| Gemini 2.0 Flash | 10 RPM | ~1500 req/day | Primary, best quality/speed |
| Groq Llama 3 70B | 30 RPM | 14.4K tokens/min | Ultra-fast inference |
| Ollama Llama 3 8B | Unlimited | Unlimited | Needs 8GB RAM minimum |

### Model Router Strategy

```
Priority 1: Gemini 2.0 Flash
     │ (rate limited? / error?)
     ▼
Priority 2: Groq - Llama 3 70B
     │ (rate limited? / error?)
     ▼
Priority 3: Ollama - Llama 3 8B (local, always available)
```

---

## LangChain Usage (Strategic)

### USE LangChain For:
- Document loaders (PyPDFLoader, Docx2txtLoader, TextLoader)
- Text splitters (RecursiveCharacterTextSplitter)
- Embedding interface (via FastEmbed)
- LLM calls (ChatGoogleGenerativeAI, ChatGroq)
- Output parsers (StrOutputParser, JsonOutputParser)
- Prompt templates (ChatPromptTemplate)
- Qdrant vectorstore integration
- Callbacks (for tracing hooks)

### CUSTOM Code For:
- Guardrails (PII detection, injection defense, output validation)
- Model Router (multi-model routing with fallback)
- Semantic Cache (Redis-based similarity matching)
- Cost Tracker (token counting, budget alerts)
- Tracer (request logging, latency tracking)
- Prompt Registry (CRUD, versioning, A/B testing)
- Evaluation pipeline (RAGAS integration)

---

## Python Dependencies

```
# Core
fastapi>=0.111.0
uvicorn>=0.30.0
pydantic>=2.7.0
pydantic-settings>=2.3.0
python-dotenv>=1.0.0

# LangChain
langchain>=0.2.0
langchain-google-genai>=1.0.0
langchain-groq>=0.1.0
langchain-community>=0.2.0
langchain-core>=0.2.0

# Embeddings & Reranking
fastembed>=0.3.0
sentence-transformers>=3.0.0

# Vector DB
qdrant-client>=1.9.0

# Databases
asyncpg>=0.29.0
sqlalchemy>=2.0.0
alembic>=1.13.0
redis>=5.0.0

# Document Processing
pypdf>=4.0.0
python-docx>=1.1.0
python-multipart>=0.0.9

# Evaluation
ragas>=0.1.10
datasets>=2.19.0

# Observability
structlog>=24.1.0

# HTTP Client (for Ollama)
httpx>=0.27.0
```

---

## AWS Services (Free Tier)

| Service | Tier | Free Limit | Our Usage |
|---------|------|-----------|-----------|
| EC2 | t2.micro | 750 hrs/mo | Backend + Qdrant (Docker) |
| RDS | db.t3.micro | 750 hrs/mo, 20GB | PostgreSQL |
| ElastiCache | t3.micro | 750 hrs/mo | Redis |
| S3 | Standard | 5GB, 20K GET | Frontend + documents |
| CloudFront | - | 1TB/mo transfer | CDN for React app |
| ECR | - | 500MB | Docker images |
| CloudWatch | - | 10 metrics, 5GB logs | Monitoring |
| ALB | - | 750 hrs/mo | Load balancer |
