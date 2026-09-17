"""The ledgered crowd (plan 015): personas, crowd_runs, persona_days.

Three new tables beside the untouched ``simulation_runs`` log:

* ``personas`` — who exists. Keyed by ``(population_id, persona_code)``; a
  population is generated once and reused every day, so this is a per-population
  upsert table like the input tables.
* ``crowd_runs`` — one row per (population, symbol, day, run). APPEND-ONLY with a
  UUID PK and a deliberately non-unique ``(symbol, simulation_date)`` index, for
  exactly the reason ``simulation_runs`` has one: a verdict is never rewritten.
* ``persona_days`` — one row per persona per run: wallet before, input hash,
  decision, executed order, wallet after, model, tokens, cost. A persona's current
  state is its latest row. APPEND-ONLY, FK to ``crowd_runs``.

All three get Row Level Security enabled with no policies, matching 0008.

Revision ID: 20260917_0009
Revises: 20260815_0008
Create Date: 2026-09-17 00:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20260917_0009"
down_revision = "20260815_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "personas",
        sa.Column("population_id", sa.String(40), primary_key=True),
        sa.Column("persona_code", sa.String(16), primary_key=True),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("archetype", sa.String(30), nullable=False),
        sa.Column("model_provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(60), nullable=False),
        sa.Column("reasoning_effort", sa.String(12), nullable=True),
        sa.Column("traits", JSONB(), nullable=False),
        sa.Column("reads", JSONB(), nullable=False),
        sa.Column("sees_whale_alert", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sees_retail_chatter", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("initial_cash_usd", sa.Float(), nullable=False),
        sa.Column("initial_btc_fraction", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_personas_symbol", "personas", ["symbol"])

    op.create_table(
        "crowd_runs",
        sa.Column("run_id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("n_personas", sa.Integer(), nullable=False),
        sa.Column("n_called", sa.Integer(), nullable=False),
        sa.Column("n_fallback", sa.Integer(), nullable=False),
        sa.Column("buy_usd", sa.Float(), nullable=False),
        sa.Column("sell_usd", sa.Float(), nullable=False),
        sa.Column("net_flow_usd", sa.Float(), nullable=False),
        sa.Column("gross_flow_usd", sa.Float(), nullable=False),
        sa.Column("crowd_equity_usd", sa.Float(), nullable=False),
        sa.Column("flow_ratio", sa.Float(), nullable=False),
        sa.Column("activity_ratio", sa.Float(), nullable=False),
        sa.Column("heads_buy", sa.Integer(), nullable=False),
        sa.Column("heads_sell", sa.Integer(), nullable=False),
        sa.Column("heads_hold", sa.Integer(), nullable=False),
        # Nullable by design: unmeasured stays NULL, never 0.0.
        sa.Column("headcount_herding", sa.Float(), nullable=True),
        sa.Column("capital_herding", sa.Float(), nullable=True),
        sa.Column("crowd_implied_move_pct", sa.Float(), nullable=True),
        sa.Column("verdict", sa.String(10), nullable=False),
        sa.Column("verdict_margin", sa.Float(), nullable=False),
        sa.Column("mm_inventory_btc", sa.Float(), nullable=False),
        sa.Column("mm_cash_usd", sa.Float(), nullable=False),
        sa.Column("mm_equity_usd", sa.Float(), nullable=False),
        sa.Column("mm_fee_income_usd", sa.Float(), nullable=False),
        sa.Column("trap_side", sa.String(16), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("forced_flows", JSONB(), nullable=False),
        sa.Column("warnings", JSONB(), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
    )
    op.create_index(
        "ix_crowd_runs_symbol_date", "crowd_runs", ["symbol", "simulation_date"]
    )
    op.create_index(
        "ix_crowd_runs_population_date", "crowd_runs", ["population_id", "simulation_date"]
    )

    op.create_table(
        "persona_days",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            sa.UUID(as_uuid=True),
            sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("archetype", sa.String(30), nullable=False),
        sa.Column("model", sa.String(60), nullable=False),
        # Flattened for grouping; the full objects live in the JSONB columns.
        sa.Column("action", sa.String(6), nullable=False),
        sa.Column("trigger", sa.String(40), nullable=False),
        sa.Column("is_fallback", sa.Boolean(), nullable=False),
        sa.Column("order_usd", sa.Float(), nullable=False),
        sa.Column("order_btc", sa.Float(), nullable=False),
        sa.Column("cash_after", sa.Float(), nullable=False),
        sa.Column("btc_after", sa.Float(), nullable=False),
        sa.Column("equity_after", sa.Float(), nullable=False),
        sa.Column("unrealized_pnl_pct_after", sa.Float(), nullable=True),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("latency_s", sa.Float(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("state_before", JSONB(), nullable=False),
        sa.Column("decision", JSONB(), nullable=False),
        sa.Column("order_detail", JSONB(), nullable=False),
        sa.Column("state_after", JSONB(), nullable=False),
    )
    op.create_index("ix_persona_days_run", "persona_days", ["run_id"])
    op.create_index(
        "ix_persona_days_persona_date",
        "persona_days",
        ["population_id", "persona_code", "simulation_date"],
    )

    for table in ("personas", "crowd_runs", "persona_days"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_persona_days_persona_date", table_name="persona_days")
    op.drop_index("ix_persona_days_run", table_name="persona_days")
    op.drop_table("persona_days")
    op.drop_index("ix_crowd_runs_population_date", table_name="crowd_runs")
    op.drop_index("ix_crowd_runs_symbol_date", table_name="crowd_runs")
    op.drop_table("crowd_runs")
    op.drop_index("ix_personas_symbol", table_name="personas")
    op.drop_table("personas")
