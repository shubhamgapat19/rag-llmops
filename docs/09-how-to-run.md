# How to Run — RAG + LLMOps System

## Prerequisites

- **Docker Desktop** (for Postgres, Redis, Qdrant)
- **Python 3.10+**
- **Node.js 18+** (for frontend)
- **Free API Keys**:
  - Gemini: https://aistudio.google.com/apikey
  - Groq: https://console.groq.com/keys

---

## Option 1: Docker Compose (Full Stack)

Runs backend + all databases in one command.

```bash
cd rag-llmops

# 1. Create .env file
cp backend/.env.example backend/.env
# Edit backend/.env → add your GEMINI_API_KEY and GROQ_API_KEY

# 2. Start everything
docker-compose up --build

# 3. (Separate terminal) Start frontend
cd frontend
cp .env.example .env
npm install
npm run dev
```

**Done!**
- Backend API: http://localhost:8000/docs
- Frontend: http://localhost:5173
- Qdrant Dashboard: http://localhost:6333/dashboard

---

## Option 2: Local Development (Manual Setup)

### Step 1 — Start Database Services

```bash
# PostgreSQL
docker run -d --name postgres \
  -p 5432:5432 \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=ragllmops \
  postgres:16-alpine

# Redis
docker run -d --name redis -p 6379:6379 redis:7-alpine

# Qdrant
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant:latest
```

### Step 2 — Setup Backend

```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (Mac/Linux)
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"
```

### Step 3 — Configure Environment

```bash
cp .env.example .env
```

Edit `backend/.env` and fill in:
```env
GEMINI_API_KEY=your-actual-gemini-key
GROQ_API_KEY=your-actual-groq-key
```

All other defaults work out of the box for local development.

### Step 4 — Run Database Migrations

```bash
alembic upgrade head
```

This creates all tables (documents, prompts, traces, cost_daily, eval_runs).

### Step 5 — Start Backend Server

```bash
uvicorn main:app --reload --port 8000
```

### Step 6 — Start Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

---

## Verification Checklist

After starting, verify everything works:

| Check | URL | Expected |
|-------|-----|----------|
| Backend health | http://localhost:8000/health | `{"status": "healthy", ...}` |
| API docs | http://localhost:8000/docs | Swagger UI |
| Frontend | http://localhost:5173 | Dashboard with sidebar |
| Qdrant | http://localhost:6333/dashboard | Qdrant web UI |

---

## Common Commands

| Task | Command |
|------|---------|
| Stop Docker services | `docker-compose down` |
| Reset database | `docker-compose down -v` then `docker-compose up --build` |
| Run backend tests | `cd backend && pytest tests/unit -v` |
| Run evaluation | `cd backend && python -m eval.run_eval` |
| Build frontend for prod | `cd frontend && npm run build` |
| View logs | `docker-compose logs -f backend` |

---

## Troubleshooting

### "Connection refused" on database
- Ensure Docker containers are running: `docker ps`
- Check ports aren't taken: `netstat -an | findstr 5432`

### "GEMINI_API_KEY not set"
- Ensure `.env` file exists in `backend/` directory
- Ensure the key is correct (no extra spaces/quotes)

### "alembic upgrade head" fails
- Ensure PostgreSQL is running and accessible
- Check DATABASE_URL in `.env` matches your Postgres setup

### Frontend shows "Network Error"
- Ensure backend is running on port 8000
- The Vite proxy forwards `/api/*` to `http://localhost:8000` automatically

### First-time model download is slow
- BGE embeddings (~400MB) download on first query
- Reranker model (~80MB) also downloads on first use
- Subsequent starts use cached models

---

## Architecture Diagram (When Running)

```
Browser :5173 ──► Vite Dev Server ──proxy──► FastAPI :8000
                                                │
                                    ┌───────────┼───────────┐
                                    ▼           ▼           ▼
                               PostgreSQL   Qdrant      Redis
                                :5432       :6333       :6379
                                    │           │           │
                              Metadata &    Vector      Semantic
                              Traces        Chunks      Cache +
                                                        Rate Limit
```

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | development | Environment mode |
| `API_KEY` | dev-api-key-change-in-production | Auth key for API requests |
| `GEMINI_API_KEY` | — | Google Gemini API key (required) |
| `GROQ_API_KEY` | — | Groq API key (required for fallback) |
| `OLLAMA_BASE_URL` | http://localhost:11434 | Local Ollama endpoint |
| `DATABASE_URL` | postgresql+asyncpg://postgres:postgres@localhost:5432/ragllmops | Postgres connection |
| `REDIS_URL` | redis://localhost:6379 | Redis connection |
| `QDRANT_HOST` | localhost | Qdrant host |
| `QDRANT_PORT` | 6333 | Qdrant port |
| `QDRANT_COLLECTION` | documents | Qdrant collection name |
| `CHUNK_SIZE` | 512 | Document chunk size (tokens) |
| `CHUNK_OVERLAP` | 50 | Overlap between chunks |
| `TOP_K` | 10 | Vectors to retrieve |
| `RERANK_TOP_K` | 5 | Top results after reranking |
| `CACHE_TTL_SECONDS` | 3600 | Cache expiry (1 hour) |
| `RATE_LIMIT_PER_MINUTE` | 30 | Max requests per minute per user |
| `DAILY_BUDGET_USD` | 1.0 | Daily LLM cost budget |
