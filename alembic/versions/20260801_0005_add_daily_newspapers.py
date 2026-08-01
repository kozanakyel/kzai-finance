"""Add daily_newspapers table (plan 014 — per-day multi-source newspaper).

Revision ID: 20260801_0005
Revises: 20260725_0004
Create Date: 2026-08-01 00:00:00

Unlike `simulation_runs`/`calibration_runs`, this is a per-day INPUT table:
composite `(symbol, date)` PK, upsert-on-conflict, re-creation overwrites.
See core/domain/entities.py::DailyNewspaper.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "20260801_0005"
down_revision = "20260725_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_newspapers",
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("digest", postgresql.JSONB(), nullable=False),
        sa.Column("queries", postgresql.JSONB(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("warnings", postgresql.JSONB(), nullable=False),
        sa.Column("sources_ok", sa.Integer(), nullable=False),
        sa.Column("sources_total", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("symbol", "date"),
    )
    op.create_index(
        "ix_daily_newspapers_symbol_date",
        "daily_newspapers",
        ["symbol", "date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_daily_newspapers_symbol_date", table_name="daily_newspapers")
    op.drop_table("daily_newspapers")
