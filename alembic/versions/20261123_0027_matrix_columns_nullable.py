"""The payoff matrix and the trap label are no longer computed: their columns may be empty.

Since 2026-11-23 KZAI keeps the population and its facts only; the analyst note, the payoff
matrix, the trap label and the town talk left the chain. ``crowd_runs.trap_side`` and
``crowd_runs.forced_flows`` stay (older days keep their values and their anchors hash them),
and new days write null.

Revision ID: 20261123_0027
Revises: 20261122_0026
Create Date: 2026-11-23 12:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261123_0027"
down_revision = "20261122_0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("crowd_runs", "trap_side", existing_type=sa.String(16), nullable=True)
    op.alter_column("crowd_runs", "forced_flows", existing_type=JSONB(), nullable=True)


def downgrade() -> None:
    op.alter_column("crowd_runs", "forced_flows", existing_type=JSONB(), nullable=False)
    op.alter_column("crowd_runs", "trap_side", existing_type=sa.String(16), nullable=False)
