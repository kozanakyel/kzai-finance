"""Add simulation_runs table (append-only run log).

Revision ID: 20260719_0003
Revises: 20260227_0002
Create Date: 2026-07-19 00:00:00

The index on (symbol, simulation_date) is deliberately NON-UNIQUE: several runs of
the same day must coexist, so a re-run appends rather than overwriting the earlier
verdict. See core/domain/simulation_record.py.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "20260719_0003"
down_revision = "20260227_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "simulation_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("engine_version", sa.String(length=40), nullable=False),
        sa.Column("final_short_term_bias", sa.String(length=20), nullable=False),
        sa.Column("final_medium_term_bias", sa.String(length=20), nullable=False),
        sa.Column("final_confidence", sa.Float(), nullable=False),
        sa.Column("total_buy_pressure", sa.Float(), nullable=False),
        sa.Column("total_sell_pressure", sa.Float(), nullable=False),
        sa.Column("total_hold_percentage", sa.Float(), nullable=False),
        sa.Column("weighted_capital_flow", sa.Float(), nullable=False),
        sa.Column("dominant_emotion", sa.String(length=20), nullable=False),
        sa.Column("net_market_bias", sa.String(length=20), nullable=False),
        # Nullable: an unmeasured statistic stays NULL, never 0.0.
        sa.Column("herding_intensity", sa.Float(), nullable=True),
        sa.Column("herding_direction", sa.Float(), nullable=True),
        sa.Column("capital_weighted_herding", sa.Float(), nullable=True),
        sa.Column("ml_prediction", sa.String(length=10), nullable=False),
        sa.Column("ml_confidence", sa.Float(), nullable=False),
        sa.Column("latest_price", sa.Float(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(
        "ix_simulation_runs_symbol_date",
        "simulation_runs",
        ["symbol", "simulation_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_simulation_runs_symbol_date", table_name="simulation_runs")
    op.drop_table("simulation_runs")
