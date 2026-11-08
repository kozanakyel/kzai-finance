"""What a person remembers of their own weeks and months (v3 step 2b).

``person_memories``: a week written on the Sunday, a month written on its last day, in the
person's own words; append-only (UUID PK, FK to ``crowd_runs`` with cascade, RLS with no
policies). Nothing is deleted. The prompt reads the last eight weeks and every month.

Revision ID: 20261108_0020
Revises: 20261108_0019
Create Date: 2026-11-08 22:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261108_0020"
down_revision = "20261108_0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "person_memories",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_person_memories_run", "person_memories", ["run_id"])
    op.create_index("ix_person_memories_persona_period", "person_memories",
                    ["population_id", "symbol", "persona_code", "period_end"])
    op.execute("ALTER TABLE person_memories ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_person_memories_persona_period", table_name="person_memories")
    op.drop_index("ix_person_memories_run", table_name="person_memories")
    op.drop_table("person_memories")
