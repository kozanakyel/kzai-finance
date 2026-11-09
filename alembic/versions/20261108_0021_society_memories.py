"""What the society remembers (v3 step 2b).

``society_memories``: a day the crowd will talk about (``event``) and each month, append-only
(UUID PK, FK to ``crowd_runs`` with cascade, RLS with no policies). Nothing is deleted.

Revision ID: 20261108_0021
Revises: 20261108_0020
Create Date: 2026-11-08 23:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20261108_0021"
down_revision = "20261108_0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "society_memories",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("facts", JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_society_memories_run", "society_memories", ["run_id"])
    op.create_index("ix_society_memories_period", "society_memories", ["population_id", "symbol", "period_end"])
    op.execute("ALTER TABLE society_memories ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_society_memories_period", table_name="society_memories")
    op.drop_index("ix_society_memories_run", table_name="society_memories")
    op.drop_table("society_memories")
