"""What people thought on a night their stop sold for them.

``persona_stop_views``: one row per person per live night on which a stop placed their order,
asked after the run was stored. An opinion, never an order: no wallet, flow, verdict, journal
or feed reads it. Append-only (UUID PK, FK to ``crowd_runs`` with cascade, RLS with no
policies). No stored row changes; days sealed before this table are checked by the column list
of their own seal.

Revision ID: 20261228_0030
Revises: 20261223_0029
Create Date: 2026-12-28 15:30:00
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261228_0030"
down_revision = "20261223_0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persona_stop_views",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("archetype", sa.String(30), nullable=False),
        sa.Column("model", sa.String(60), nullable=False),
        sa.Column("rule", sa.String(24), nullable=False),
        sa.Column("would_have_looked", sa.Boolean(), nullable=False),
        sa.Column("wallet", JSONB(), nullable=False),
        sa.Column("decision", JSONB(), nullable=False),
        sa.Column("tool_calls", JSONB(), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("latency_s", sa.Float(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        if_not_exists=True,
    )
    op.create_index("ix_persona_stop_views_run", "persona_stop_views", ["run_id"], if_not_exists=True)
    op.create_index("ix_persona_stop_views_population_date", "persona_stop_views",
                    ["population_id", "symbol", "simulation_date"], if_not_exists=True)
    op.execute("ALTER TABLE persona_stop_views ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_persona_stop_views_population_date", table_name="persona_stop_views")
    op.drop_index("ix_persona_stop_views_run", table_name="persona_stop_views")
    op.drop_table("persona_stop_views")
