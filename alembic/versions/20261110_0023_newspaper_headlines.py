"""Newspaper headlines: a headline and a one-sentence deck per section of a stored paper.

``newspaper_headlines``: append-only, one row per (paper, section) per generation; presentation
only, the crowd never reads it. ``paper_generated_at`` is the paper's own ``generated_at``, so a
re-created paper never shows the old one's headlines. RLS on with no policies.

Revision ID: 20261110_0023
Revises: 20261108_0022
Create Date: 2026-11-10 12:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261110_0023"
down_revision = "20261108_0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "newspaper_headlines",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("paper_date", sa.Date(), nullable=False),
        sa.Column("section", sa.String(40), nullable=False),
        sa.Column("headline", sa.Text(), nullable=True),
        sa.Column("deck", sa.Text(), nullable=True),
        sa.Column("warning", sa.Text(), nullable=True),
        sa.Column("paper_generated_at", sa.DateTime(), nullable=False),
        sa.Column("model", sa.String(64), nullable=False, server_default=""),
        sa.Column("prompt_version", sa.String(32), nullable=False, server_default=""),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("source", sa.String(16), nullable=False, server_default="daily_run"),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_newspaper_headlines_day", "newspaper_headlines", ["symbol", "paper_date"])
    op.execute("ALTER TABLE newspaper_headlines ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_newspaper_headlines_day", table_name="newspaper_headlines")
    op.drop_table("newspaper_headlines")
