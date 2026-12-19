"""Kirke Studio's after-budget chain: one count per day, e.g. requests to OpenRouter's free models.

Revision ID: 0006
Revises: 0005
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "llm_counters",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("key", sa.String(60), primary_key=True),
        sa.Column("count", sa.Integer, nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("llm_counters")
