"""SQLAlchemy ORM models — maps to PostgreSQL tables.

Each class here becomes a table in the database.
Alembic reads these to auto-generate migrations.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


class Document(Base):
    """Ingested document metadata."""

    __tablename__ = "documents"

    id = Column(String(36), primary_key=True)
    filename = Column(String(500), nullable=False)
    content_type = Column(String(100), nullable=False)
    file_size = Column(Integer, nullable=False)
    chunk_count = Column(Integer, default=0)
    chunk_strategy = Column(String(50), default="recursive")
    status = Column(String(20), default="processing")  # processing, completed, failed

    created_at = Column(DateTime(timezone=True), default=utcnow)


class Prompt(Base):
    """Prompt versioning and A/B testing."""

    __tablename__ = "prompts"

    id = Column(String(36), primary_key=True)
    name = Column(String(100), nullable=False)       # e.g., "rag_answer"
    version = Column(Integer, nullable=False)
    template = Column(Text, nullable=False)

    # A/B testing
    is_active = Column(Boolean, default=False)
    weight = Column(Float, default=0.0)  # 0.0 to 1.0

    # Metadata
    description = Column(Text)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Trace(Base):
    """Request trace — logs every RAG query for observability."""

    __tablename__ = "traces"

    id = Column(String(36), primary_key=True)

    # Request & Response
    question = Column(Text, nullable=False)
    answer = Column(Text)

    # Model info
    model = Column(String(100))
    prompt_version = Column(Integer)

    # Performance
    latency_ms = Column(Integer)
    tokens_in = Column(Integer)
    tokens_out = Column(Integer)
    cost_usd = Column(Float, default=0.0)

    # Flags
    cache_hit = Column(Boolean, default=False)
    guardrail_flagged = Column(Boolean, default=False)

    # Context (stored as JSON for debugging)
    context_chunks = Column(JSONB)

    created_at = Column(DateTime(timezone=True), default=utcnow)


class CostDaily(Base):
    """Daily cost aggregation per model."""

    __tablename__ = "cost_daily"

    id = Column(String(36), primary_key=True)
    date = Column(Date, nullable=False)
    model = Column(String(100), nullable=False)

    # Counters
    request_count = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Float, default=0.0)


class EvalRun(Base):
    """Evaluation pipeline results."""

    __tablename__ = "eval_runs"

    id = Column(String(36), primary_key=True)
    dataset_name = Column(String(200), nullable=False)
    total_questions = Column(Integer, default=0)

    # RAGAS metrics (stored as JSON for flexibility)
    metrics = Column(JSONB)

    created_at = Column(DateTime(timezone=True), default=utcnow)
