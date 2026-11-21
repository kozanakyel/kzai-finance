"""Tool calls made at a wake-up are stored too.

``persona_tool_calls.run_id`` becomes nullable: a wake-up belongs to no crowd run, so what a
person looked up between two closes is stored with a null run. The close's own rows keep
their run as before, and the API's per-run view is unchanged.

Revision ID: 20261121_0025
Revises: 20261115_0024
Create Date: 2026-11-21 09:00:00
"""
from __future__ import annotations

from alembic import op

revision = "20261121_0025"
down_revision = "20261115_0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("persona_tool_calls", "run_id", nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM persona_tool_calls WHERE run_id IS NULL")
    op.alter_column("persona_tool_calls", "run_id", nullable=False)
