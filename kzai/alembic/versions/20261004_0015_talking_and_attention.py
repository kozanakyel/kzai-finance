"""Talking and attention (plan 019 stage 5).

``persona_messages``: every post, friend DM and evening group message, append-only
(UUID PK, FK to ``crowd_runs`` with cascade, RLS with no policies). It is the feed the
next round and the next day read, so a row is never rewritten.
``crowd_runs`` + ``heads_asleep`` (people who did not look today: HOLD, no call);
``persona_days`` + ``round`` ("A" | "B" | NULL for reflex, asleep and checklist rows).

Revision ID: 20261004_0015
Revises: 20261004_0014
Create Date: 2026-10-04 20:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261004_0015"
down_revision = "20261004_0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persona_messages",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("round", sa.String(8), nullable=False),
        sa.Column("sender", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(6), nullable=False),
        sa.Column("recipient", sa.String(40), nullable=True),
        sa.Column("text", sa.String(280), nullable=False),
        sa.Column("reply_to", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("grounded", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_persona_messages_run", "persona_messages", ["run_id"])
    op.create_index("ix_persona_messages_population_date", "persona_messages", ["population_id", "simulation_date"])
    op.execute("ALTER TABLE persona_messages ENABLE ROW LEVEL SECURITY")
    op.add_column("crowd_runs", sa.Column("heads_asleep", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("persona_days", sa.Column("round", sa.String(8), nullable=True))


def downgrade() -> None:
    op.drop_column("persona_days", "round")
    op.drop_column("crowd_runs", "heads_asleep")
    op.drop_index("ix_persona_messages_population_date", table_name="persona_messages")
    op.drop_index("ix_persona_messages_run", table_name="persona_messages")
    op.drop_table("persona_messages")
