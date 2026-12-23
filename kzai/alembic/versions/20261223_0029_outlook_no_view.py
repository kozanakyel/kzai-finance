"""Room for "no view at this horizon" in what people expect for tomorrow.

``persona_days.outlook_tomorrow`` held at most 8 characters; "not_my_horizon" needs 14. No stored
row changes.

Revision ID: 20261223_0029
Revises: 20261221_0028
Create Date: 2026-12-23 15:00:00
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261223_0029"
down_revision = "20261221_0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("persona_days", "outlook_tomorrow", type_=sa.String(16), existing_type=sa.String(8),
                    existing_nullable=True)


def downgrade() -> None:
    # Text longer than the old column is no answer there.
    op.execute("UPDATE persona_days SET outlook_tomorrow = NULL WHERE length(outlook_tomorrow) > 8")
    op.alter_column("persona_days", "outlook_tomorrow", type_=sa.String(8), existing_type=sa.String(16),
                    existing_nullable=True)
