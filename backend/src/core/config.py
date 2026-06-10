"""Application configuration loaded from environment variables.

All settings are UPPERCASE — convention for constants/config.
Pydantic Settings maps env vars case-insensitively:
  ENV var: GEMINI_API_KEY=abc → settings.GEMINI_API_KEY
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration for the entire application."""

    # App
    APP_ENV: str = "development"
    API_KEY: str = "dev-api-key-change-in-production"
    CORS_ORIGINS: str = "http://localhost:5173"
    LOG_LEVEL: str = "INFO"

    # LLM APIs
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Databases
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/ragllmops"
    REDIS_URL: str = "redis://redis:6379"
    QDRANT_HOST: str = "qdrant"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "documents"

    # RAG Config
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    TOP_K: int = 10
    RERANK_TOP_K: int = 5
    EMBEDDING_MODEL: str = "BAAI/bge-base-en-v1.5"
    EMBEDDING_DIMENSION: int = 768
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # LLMOps Config
    CACHE_TTL_SECONDS: int = 3600
    CACHE_SIMILARITY_THRESHOLD: float = 0.95
    RATE_LIMIT_PER_MINUTE: int = 30
    DAILY_BUDGET_USD: float = 1.0
    MAX_REQUEST_LENGTH: int = 2000

    class Config:
        env_file = ".env"
        extra = "ignore"


# Singleton instance — import this everywhere
settings = Settings()
