"""Add vector_databases table.

Revision ID: 20260227_0002
Revises: 20260209_0001
Create Date: 2026-02-27 00:00:00
"""
from __future__ import annotations

from alembic import op


revision = "20260227_0002"
down_revision = "20260209_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS vector_databases (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            content TEXT NOT NULL,
            embedding vector(1536),
            metadata JSONB
        )
    """)


def downgrade() -> None:
    op.drop_table("vector_databases")
