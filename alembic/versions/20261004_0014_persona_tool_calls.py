"""Tool calls (plan 019 stage 4): ``persona_tool_calls``, append-only.

One row per tool call a person made while deciding: which tool, the arguments, the stored
result (a replay re-reads it and never searches), whether it was refused, how many search
results were kept and how many were dropped for being published after the close, and the
estimated cost. FK to ``crowd_runs`` with cascade; RLS enabled with no policies like 0009.
``persona_days`` + ``n_tool_calls`` (how many calls a person made that day).

Revision ID: 20261004_0014
Revises: 20261004_0013
Create Date: 2026-10-04 18:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20261004_0014"
down_revision = "20261004_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persona_tool_calls",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("called_at", sa.DateTime(), nullable=False),
        sa.Column("tool", sa.String(20), nullable=False),
        sa.Column("arguments", JSONB(), nullable=False),
        sa.Column("result", sa.Text(), nullable=False),
        sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("n_results", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("n_dropped_after_close", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index("ix_persona_tool_calls_run", "persona_tool_calls", ["run_id"])
    op.create_index("ix_persona_tool_calls_persona_date", "persona_tool_calls",
                    ["population_id", "persona_code", "simulation_date"])
    op.execute("ALTER TABLE persona_tool_calls ENABLE ROW LEVEL SECURITY")
    op.add_column("persona_days", sa.Column("n_tool_calls", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("persona_days", "n_tool_calls")
    op.drop_index("ix_persona_tool_calls_persona_date", table_name="persona_tool_calls")
    op.drop_index("ix_persona_tool_calls_run", table_name="persona_tool_calls")
    op.drop_table("persona_tool_calls")
