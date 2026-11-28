"""Add calibration_runs table (append-only GA calibration log).

Revision ID: 20260725_0004
Revises: 20260719_0003
Create Date: 2026-07-25 00:00:00

The index on (symbol, calibration_date) is deliberately NON-UNIQUE: several
calibration runs of the same day must coexist, so a re-run appends rather than
overwriting the earlier verdict. See core/domain/calibration_record.py.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "20260725_0004"
down_revision = "20260719_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "calibration_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("calibration_date", sa.Date(), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("calibrator_version", sa.String(length=40), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("window", sa.Integer(), nullable=False),
        sa.Column("holdout", sa.Integer(), nullable=False),
        sa.Column("closes_loaded", sa.Integer(), nullable=False),
        sa.Column("elapsed_seconds", sa.Float(), nullable=False),
        sa.Column("ga_seed", sa.Integer(), nullable=False),
        sa.Column("engine_seed", sa.Integer(), nullable=False),
        sa.Column("best_fitness", sa.Float(), nullable=False),
        sa.Column("default_fitness", sa.Float(), nullable=False),
        sa.Column("calibrated_oos_fitness", sa.Float(), nullable=False),
        sa.Column("default_oos_fitness", sa.Float(), nullable=False),
        sa.Column("verdict", sa.String(length=10), nullable=False),
        sa.Column("run_dir", sa.String(length=80), nullable=True),
        sa.Column("best_params", postgresql.JSONB(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(
        "ix_calibration_runs_symbol_date",
        "calibration_runs",
        ["symbol", "calibration_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_calibration_runs_symbol_date", table_name="calibration_runs")
    op.drop_table("calibration_runs")
