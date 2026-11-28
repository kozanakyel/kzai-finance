"""Checklist audit per crowd run (plan 019 stage 0): ``crowd_run_audits``.

One row per ``(run_id, rule_version)``: how many of the run's decisions a fixed rule
table (``ai/evaluation/checklist_audit.py``) reproduces, how many persons the rule
table would send to trade, and how many could place a BUY or a SELL at all.

It lives beside ``crowd_runs`` instead of adding columns to it because
``crowd_runs`` / ``persona_days`` are append-only: backfilling a column there would
rewrite stored runs. This table is derived and deterministic, so its conflict target
``(run_id, rule_version)`` may be upserted — a recompute yields the same row.

RLS enabled with no policies, matching 0008 / 0009.

Revision ID: 20261004_0010
Revises: 20260917_0009
Create Date: 2026-10-04 00:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20261004_0010"
down_revision = "20260917_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crowd_run_audits",
        sa.Column(
            "run_id",
            sa.UUID(as_uuid=True),
            sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("rule_version", sa.String(10), primary_key=True),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("computed_at", sa.DateTime(), nullable=False),
        sa.Column("n_people", sa.Integer(), nullable=False),
        sa.Column("n_evaluated", sa.Integer(), nullable=False),
        sa.Column("n_match", sa.Integer(), nullable=False),
        # Nullable by design: no evaluated decision means no share, never 0.0.
        sa.Column("match_share", sa.Float(), nullable=True),
        sa.Column("n_judgement", sa.Integer(), nullable=False),
        sa.Column("n_rule_trades", sa.Integer(), nullable=False),
        sa.Column("n_llm_trades", sa.Integer(), nullable=False),
        sa.Column("n_can_buy", sa.Integer(), nullable=False),
        sa.Column("n_can_sell", sa.Integer(), nullable=False),
        sa.Column("cash_share", sa.Float(), nullable=True),
        sa.Column("details", JSONB(), nullable=False),
    )
    op.create_index(
        "ix_crowd_run_audits_population_date",
        "crowd_run_audits",
        ["population_id", "simulation_date"],
    )
    op.execute("ALTER TABLE crowd_run_audits ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_crowd_run_audits_population_date", table_name="crowd_run_audits")
    op.drop_table("crowd_run_audits")
