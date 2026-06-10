# Deployment Guide

## Local Development

### Prerequisites
- Python 3.10+
- Node.js 18+
- Docker & Docker Compose
- Ollama (for local LLM fallback)

### One-Command Setup
```bash
# Clone & setup
git clone <repo-url>
cd rag-llmops

# Copy env file
cp .env.example .env
# Edit .env with your API keys (GOOGLE_API_KEY, GROQ_API_KEY)

# Start all services
docker compose up -d

# Install backend
cd backend
python -m venv .venv
.venv/Scripts/activate  # Windows
pip install -e ".[dev]"

# Run migrations
alembic upgrade head

# Seed initial prompts
python scripts/seed_prompts.py

# Start backend
uvicorn src.app:app --reload --port 8000

# In another terminal — start frontend
cd frontend
npm install
npm run dev
```

### Local Services (Docker Compose)
```
Qdrant:      localhost:6333
PostgreSQL:  localhost:5432
Redis:       localhost:6379
Backend:     localhost:8000
Frontend:    localhost:5173
```

---

## AWS Deployment (Free Tier)

### Architecture
```
S3 + CloudFront (React)  →  EC2 t2.micro (FastAPI + Qdrant)
                                    │
                         ┌──────────┼──────────┐
                         │          │          │
                     RDS (PG)  ElastiCache  S3 (docs)
                                (Redis)
```

### Step 1: Setup AWS Resources (Terraform)

```bash
cd infra/terraform

# Initialize
terraform init

# Plan
terraform plan -var-file=environments/prod.tfvars

# Apply
terraform apply -var-file=environments/prod.tfvars
```

### Step 2: Build & Push Docker Images

```bash
# Login to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build backend
cd backend
docker build -t rag-llmops-backend .
docker tag rag-llmops-backend:latest <ecr-repo-url>:latest
docker push <ecr-repo-url>:latest
```

### Step 3: Deploy to EC2

```bash
# SSH into EC2
ssh -i key.pem ec2-user@<ec2-public-ip>

# Install Docker
sudo yum update -y
sudo yum install docker -y
sudo systemctl start docker
sudo usermod -aG docker ec2-user

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Pull and run
docker-compose -f docker-compose.prod.yml up -d
```

### Step 4: Deploy Frontend to S3

```bash
cd frontend
npm run build

# Sync to S3
aws s3 sync dist/ s3://<bucket-name> --delete

# Invalidate CloudFront cache
aws cloudfront create-invalidation --distribution-id <dist-id> --paths "/*"
```

---

## CI/CD Pipeline (GitHub Actions)

### On Push to `main`:
1. Run tests (pytest)
2. Run linter (ruff)
3. Build Docker image
4. Push to ECR
5. Deploy to EC2 (via SSH)
6. Deploy frontend to S3
7. Invalidate CloudFront

### On Pull Request:
1. Run tests
2. Run linter
3. Run RAGAS evaluation
4. Comment eval results on PR
5. Block merge if metrics regress >5%

---

## Environment Variables

```env
# LLM APIs (Free)
GOOGLE_API_KEY=your-gemini-key
GROQ_API_KEY=your-groq-key
OLLAMA_BASE_URL=http://localhost:11434

# PostgreSQL
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/ragllmops

# Redis
REDIS_URL=redis://host:6379

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333

# App
APP_ENV=production
API_KEY=your-api-key-for-auth
CORS_ORIGINS=https://your-frontend-domain.com

# AWS (for S3 document storage)
AWS_ACCESS_KEY_ID=xxx
AWS_SECRET_ACCESS_KEY=xxx
AWS_REGION=us-east-1
S3_BUCKET_DOCUMENTS=rag-llmops-docs

# RAG Config
CHUNK_SIZE=512
CHUNK_OVERLAP=50
TOP_K=5
RERANK_TOP_K=3
EMBEDDING_MODEL=BAAI/bge-base-en-v1.5
CACHE_TTL=3600
CACHE_SIMILARITY_THRESHOLD=0.95
```

---

## Monitoring

### CloudWatch Metrics
- EC2 CPU/Memory utilization
- RDS connections, IOPS
- ElastiCache hit rate, memory
- Application logs (structured JSON)

### Application Metrics (via /metrics endpoints)
- Requests per minute
- Latency (P50, P95, P99)
- Cache hit rate
- Model error rates
- Cost per day

---

## Scaling Notes (Post Free Tier)

When project grows beyond free tier:

| Current | Upgrade To | When |
|---------|-----------|------|
| EC2 t2.micro | ECS Fargate (auto-scale) | >50 concurrent users |
| Single EC2 | Separate backend + Qdrant services | >100K vectors |
| RDS micro | RDS small + read replica | >10K traces/day |
| ElastiCache micro | ElastiCache small cluster | >50K cache entries |
