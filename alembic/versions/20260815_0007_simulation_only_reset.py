"""The 2026-08-15 simulation-only reset.

Everything the measured audit of 2026-08-14 (v1 post-mortem, docs/paper/) showed
to be dead weight leaves the schema:

* ``calibration_runs`` — dropped. The GA was removed; its two historical rows
  are preserved in the audit document, not in the database.
* ``news`` — dropped. The Perplexity news feed was replaced by the richer
  ``daily_newspapers`` table; sentiment is now scored from the day's distilled
  digest.
* ``simulation_runs`` — loses ``engine_version`` (versioning retired with the
  second engine), ``ml_prediction`` and ``ml_confidence`` (XGBoost removed).
  Existing rows are DELETED by owner decision: the stored record restarts
  under the clean schema. The table itself stays append-only.
* ``prices`` — loses ``buy_volume`` / ``sell_volume`` / ``buy_sell_ratio``
  (Binance-only taker split; the column encoded provider identity, not market
  behavior). Price rows are kept — they are input cache, not claims.

This migration is intentionally destructive and has no faithful downgrade:
the downgrade recreates the shapes but cannot restore deleted data.

Revision ID: 20260815_0007
Revises: 20260813_0006
Create Date: 2026-08-15 00:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260815_0007"
down_revision = "20260813_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("calibration_runs")
    op.drop_table("news")

    op.execute("DELETE FROM simulation_runs")
    op.drop_column("simulation_runs", "engine_version")
    op.drop_column("simulation_runs", "ml_prediction")
    op.drop_column("simulation_runs", "ml_confidence")

    op.drop_column("prices", "buy_volume")
    op.drop_column("prices", "sell_volume")
    op.drop_column("prices", "buy_sell_ratio")


def downgrade() -> None:
    # Shapes only — the deleted rows and column values are gone.
    op.add_column("prices", sa.Column("buy_volume", sa.Float(), nullable=False, server_default="0"))
    op.add_column("prices", sa.Column("sell_volume", sa.Float(), nullable=False, server_default="0"))
    op.add_column("prices", sa.Column("buy_sell_ratio", sa.Float(), nullable=False, server_default="1.0"))

    op.add_column("simulation_runs", sa.Column("engine_version", sa.String(40), nullable=False, server_default="unknown"))
    op.add_column("simulation_runs", sa.Column("ml_prediction", sa.String(10), nullable=True))
    op.add_column("simulation_runs", sa.Column("ml_confidence", sa.Float(), nullable=True))

    op.create_table(
        "news",
        sa.Column("symbol", sa.String(20), primary_key=True),
        sa.Column("date", sa.Date(), primary_key=True),
        sa.Column("content", sa.Text(), nullable=False),
    )
    op.create_index("ix_news_symbol_date", "news", ["symbol", "date"])

    op.create_table(
        "calibration_runs",
        sa.Column("run_id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("calibration_date", sa.Date(), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("calibrator_version", sa.String(40), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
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
        sa.Column("verdict", sa.String(10), nullable=False),
        sa.Column("run_dir", sa.String(120), nullable=False),
        sa.Column("best_params", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("payload", sa.dialects.postgresql.JSONB(), nullable=False),
    )
    op.create_index("ix_calibration_runs_symbol_date", "calibration_runs", ["symbol", "calibration_date"])
