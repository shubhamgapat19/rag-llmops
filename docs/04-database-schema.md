# Database Schema

## PostgreSQL Tables

### 1. `traces` — Request observability

Stores every RAG query for monitoring, debugging, and analytics.

```sql
CREATE TABLE traces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Request
    question TEXT NOT NULL,
    answer TEXT,
    
    -- Retrieval info
    chunks_retrieved INTEGER,
    chunks_used INTEGER,
    retrieval_scores JSONB,          -- [{chunk_id, score}]
    
    -- Model info
    model_used VARCHAR(100),
    model_provider VARCHAR(50),       -- google, groq, ollama
    prompt_version VARCHAR(50),
    
    -- Performance
    latency_ms INTEGER,
    total_tokens INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_usd DECIMAL(10, 6),
    
    -- Quality
    cache_hit BOOLEAN DEFAULT FALSE,
    guardrail_triggered BOOLEAN DEFAULT FALSE,
    guardrail_reason TEXT,
    
    -- Metadata
    user_id VARCHAR(100),
    session_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_traces_created_at ON traces(created_at);
CREATE INDEX idx_traces_model ON traces(model_used);
CREATE INDEX idx_traces_session ON traces(session_id);
```

### 2. `prompts` — Prompt versioning & A/B testing

```sql
CREATE TABLE prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    name VARCHAR(100) NOT NULL,          -- e.g., "rag_answer", "guardrail_check"
    version INTEGER NOT NULL,
    template TEXT NOT NULL,               -- The actual prompt template
    
    -- A/B testing
    is_active BOOLEAN DEFAULT FALSE,
    traffic_weight DECIMAL(3, 2) DEFAULT 1.0,  -- 0.0 to 1.0
    
    -- Metadata
    description TEXT,
    variables JSONB,                      -- Expected template variables
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(name, version)
);

CREATE INDEX idx_prompts_active ON prompts(name, is_active);
```

### 3. `cost_daily` — Daily cost aggregation

```sql
CREATE TABLE cost_daily (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    date DATE NOT NULL,
    model VARCHAR(100) NOT NULL,
    provider VARCHAR(50) NOT NULL,
    
    total_requests INTEGER DEFAULT 0,
    total_tokens INTEGER DEFAULT 0,
    total_input_tokens INTEGER DEFAULT 0,
    total_output_tokens INTEGER DEFAULT 0,
    total_cost_usd DECIMAL(10, 6) DEFAULT 0,
    
    avg_latency_ms INTEGER,
    p95_latency_ms INTEGER,
    cache_hit_rate DECIMAL(5, 4),
    
    UNIQUE(date, model)
);

CREATE INDEX idx_cost_daily_date ON cost_daily(date);
```

### 4. `documents` — Ingested document metadata

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    filename VARCHAR(500) NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    file_size_bytes INTEGER,
    file_hash VARCHAR(64) UNIQUE,        -- SHA256 for dedup
    
    -- Processing info
    chunks_count INTEGER,
    status VARCHAR(20) DEFAULT 'processing',  -- processing, ready, failed
    error_message TEXT,
    
    -- Metadata
    uploaded_at TIMESTAMP DEFAULT NOW(),
    processed_at TIMESTAMP
);

CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_documents_hash ON documents(file_hash);
```

### 5. `eval_runs` — Evaluation results

```sql
CREATE TABLE eval_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    run_name VARCHAR(200),
    prompt_version VARCHAR(50),
    model_used VARCHAR(100),
    
    -- RAGAS metrics
    faithfulness DECIMAL(5, 4),
    answer_relevancy DECIMAL(5, 4),
    context_precision DECIMAL(5, 4),
    context_recall DECIMAL(5, 4),
    
    -- Custom metrics
    hallucination_rate DECIMAL(5, 4),
    avg_latency_ms INTEGER,
    total_cost_usd DECIMAL(10, 6),
    
    -- Metadata
    num_samples INTEGER,
    details JSONB,                        -- Per-sample results
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_eval_runs_created ON eval_runs(created_at);
```

---

## Qdrant Collection Schema

```
Collection: "documents"
├── Vector: 768 dimensions (BGE-base-en-v1.5)
├── Distance: Cosine
│
└── Payload:
    ├── text (string)           — Chunk content
    ├── document_id (string)    — FK to PostgreSQL documents table
    ├── filename (string)       — Source filename
    ├── chunk_index (integer)   — Position in document
    ├── file_type (string)      — pdf, docx, txt, md
    └── created_at (string)     — Timestamp
```

---

## Redis Keys

```
Semantic Cache:
├── cache:embedding:{hash}  → Cached response JSON (TTL: 1 hour)
└── cache:stats             → Hit/miss counters

Rate Limiting:
├── rate:{api_key}:{minute} → Request count (TTL: 60s)
└── rate:{api_key}:{day}    → Daily count (TTL: 86400s)

Model Health:
├── health:gemini            → last_success, error_count
├── health:groq              → last_success, error_count
└── health:ollama            → last_success, error_count
```

---

## Entity Relationship

```
┌──────────────┐         ┌──────────────┐
│  documents   │────────▶│  Qdrant      │
│              │  1:N     │  (vectors)   │
│  file_hash   │         │  document_id │
└──────────────┘         └──────────────┘

┌──────────────┐         ┌──────────────┐
│   prompts    │────────▶│   traces     │
│              │  1:N     │              │
│  name+ver    │         │ prompt_ver   │
└──────────────┘         └──────────────┘

┌──────────────┐         ┌──────────────┐
│   traces     │────────▶│  cost_daily  │
│              │  N:1     │              │
│  (per req)   │  (agg)  │  (per day)   │
└──────────────┘         └──────────────┘

┌──────────────┐
│  eval_runs   │  (standalone, references prompt_version + model)
└──────────────┘
```
