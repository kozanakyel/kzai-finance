"""Who reads whom, as it changes (v3 step 2a).

``persona_relations``: one row per follow or unfollow a person chose, with their reason,
append-only (UUID PK, FK to ``crowd_runs`` with cascade, RLS with no policies). A person's
follows on a day are the seed lists in their ``persona.yaml`` plus every earlier row.

Revision ID: 20261108_0019
Revises: 20261107_0018
Create Date: 2026-11-08 18:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261108_0019"
down_revision = "20261107_0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persona_relations",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.UUID(as_uuid=True), sa.ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("population_id", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("simulation_date", sa.Date(), nullable=False),
        sa.Column("persona_code", sa.String(16), nullable=False),
        sa.Column("other_code", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_persona_relations_run", "persona_relations", ["run_id"])
    op.create_index("ix_persona_relations_population_date", "persona_relations",
                    ["population_id", "symbol", "simulation_date"])
    op.execute("ALTER TABLE persona_relations ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_persona_relations_population_date", table_name="persona_relations")
    op.drop_index("ix_persona_relations_run", table_name="persona_relations")
    op.drop_table("persona_relations")
