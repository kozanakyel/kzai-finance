"""Wake-ups between two closes (v3 step 3).

``persona_wakes``: one row per person per wake-up (08:00 and 16:00 UTC): whether they looked,
their mood, what they did and the words they wrote; append-only, RLS with no policies. Words only.
``persona_relations.run_id`` becomes nullable: a follow change made at a wake-up has no close run.

Revision ID: 20261108_0022
Revises: 20261108_0021
Create Date: 2026-11-08 23:59:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20261108_0022"
down_revision = "20261108_0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persona_wakes",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("slot", sa.String(16), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("local_time", sa.String(8), nullable=False, server_default=""),
        sa.Column("doing", sa.Text(), nullable=False, server_default=""),
        sa.Column("looked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mood", sa.String(16), nullable=False, server_default=""),
        sa.Column("action", sa.String(24), nullable=False, server_default=""),
        sa.Column("probabilities", JSONB(), nullable=False, server_default="{}"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("post", sa.Text(), nullable=True),
        sa.Column("dms", JSONB(), nullable=False, server_default="[]"),
        sa.Column("follow", JSONB(), nullable=True),
        sa.Column("unfollow", JSONB(), nullable=True),
        sa.Column("answered_by", sa.String(64), nullable=False, server_default=""),
        sa.Column("tokens_in", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_persona_wakes_day", "persona_wakes", ["population_id", "symbol", "simulation_date", "slot"])
    op.execute("ALTER TABLE persona_wakes ENABLE ROW LEVEL SECURITY")
    op.alter_column("persona_relations", "run_id", nullable=True)


def downgrade() -> None:
    op.alter_column("persona_relations", "run_id", nullable=False)
    op.drop_index("ix_persona_wakes_day", table_name="persona_wakes")
    op.drop_table("persona_wakes")
