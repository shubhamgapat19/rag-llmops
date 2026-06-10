"""initial schema

Revision ID: 001
Revises:
Create Date: 2024-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Documents table
    op.create_table(
        "documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("filename", sa.String(500), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("file_size", sa.Integer, nullable=False),
        sa.Column("chunk_count", sa.Integer, default=0),
        sa.Column("chunk_strategy", sa.String(50), default="recursive"),
        sa.Column("status", sa.String(20), default="processing"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Prompts table
    op.create_table(
        "prompts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("template", sa.Text, nullable=False),
        sa.Column("is_active", sa.Boolean, default=False),
        sa.Column("weight", sa.Float, default=0.0),
        sa.Column("description", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Traces table
    op.create_table(
        "traces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("answer", sa.Text),
        sa.Column("model", sa.String(100)),
        sa.Column("prompt_version", sa.Integer),
        sa.Column("latency_ms", sa.Integer),
        sa.Column("tokens_in", sa.Integer),
        sa.Column("tokens_out", sa.Integer),
        sa.Column("cost_usd", sa.Float, default=0.0),
        sa.Column("cache_hit", sa.Boolean, default=False),
        sa.Column("guardrail_flagged", sa.Boolean, default=False),
        sa.Column("context_chunks", JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Cost daily table
    op.create_table(
        "cost_daily",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("request_count", sa.Integer, default=0),
        sa.Column("total_tokens", sa.Integer, default=0),
        sa.Column("total_cost_usd", sa.Float, default=0.0),
    )

    # Eval runs table
    op.create_table(
        "eval_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("dataset_name", sa.String(200), nullable=False),
        sa.Column("total_questions", sa.Integer, default=0),
        sa.Column("metrics", JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Indexes for common queries
    op.create_index("ix_traces_created_at", "traces", ["created_at"])
    op.create_index("ix_traces_model", "traces", ["model"])
    op.create_index("ix_cost_daily_date", "cost_daily", ["date"])
    op.create_index("ix_prompts_name_version", "prompts", ["name", "version"])


def downgrade() -> None:
    op.drop_table("eval_runs")
    op.drop_table("cost_daily")
    op.drop_table("traces")
    op.drop_table("prompts")
    op.drop_table("documents")
