"""Memory (plan 019 stage 6): ``persona_beliefs``, append-only.

One row per belief a person wrote on a Sunday reflection: the sentence, the
``my_experience`` fact it was written from (verbatim), and the note of the week. A
person's current beliefs are the rows of their newest reflection date; older rows are
history for the People page. FK to ``crowd_runs`` with cascade; RLS with no policies.

Revision ID: 20261004_0016
Revises: 20261004_0015
Create Date: 2026-10-04 22:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261004_0016"
down_revision = "20261004_0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persona_beliefs",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("text", sa.String(280), nullable=False),
        sa.Column("from_fact", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_persona_beliefs_run", "persona_beliefs", ["run_id"])
    op.create_index("ix_persona_beliefs_persona_date", "persona_beliefs", ["population_id", "persona_code", "simulation_date"])
    op.execute("ALTER TABLE persona_beliefs ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_persona_beliefs_persona_date", table_name="persona_beliefs")
    op.drop_index("ix_persona_beliefs_run", table_name="persona_beliefs")
    op.drop_table("persona_beliefs")
