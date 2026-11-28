"""Questions left on the site: the guard's reading, the acknowledgement and the owner's daily digest.

Revision ID: 0002
Revises: 0001
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("requests", sa.Column("guard", postgresql.JSONB))
    op.add_column("requests", sa.Column("ack_sent_at", sa.DateTime(timezone=True)))
    op.add_column("requests", sa.Column("digested_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("requests", "digested_at")
    op.drop_column("requests", "ack_sent_at")
    op.drop_column("requests", "guard")
