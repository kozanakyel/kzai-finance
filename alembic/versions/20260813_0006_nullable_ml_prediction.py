"""Make simulation_runs.ml_prediction / ml_confidence nullable.

Revision ID: 20260813_0006
Revises: 20260801_0005
Create Date: 2026-08-13 00:00:00

`ml_prediction` echoes the day's XGBoost call onto the run so the row is
scoreable on its own, and `ai/ml/track_record.py` scores it as the "XGBoost
baseline". NOT NULL forced every writer to invent a value when it had no
prediction to echo — the numeric-engine forecast path did exactly that, storing
"NEUTRAL"/0.5 on every `engine-numeric-v1`/`v2` row (2026-07-25 onward), so that
segment's XGBoost baseline was really an always-NEUTRAL forecaster.

Nullable brings these two columns in line with the herding columns and with the
project rule that an unmeasured quantity stays NULL rather than being faked.

`simulation_runs` is append-only: this migration only relaxes the constraint. It
deliberately does NOT rewrite the historical fabricated values — published rows
are never rewritten. The contaminated range is documented instead.

Downgrade backfills the old defaults, because NOT NULL cannot be restored while
NULLs exist. That backfill is lossy (it re-introduces fabricated values), which
is one more reason not to run it.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260813_0006"
down_revision = "20260801_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "simulation_runs",
        "ml_prediction",
        existing_type=sa.String(length=10),
        nullable=True,
    )
    op.alter_column(
        "simulation_runs",
        "ml_confidence",
        existing_type=sa.Float(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute(
        "UPDATE simulation_runs SET ml_prediction = 'NEUTRAL' "
        "WHERE ml_prediction IS NULL"
    )
    op.execute(
        "UPDATE simulation_runs SET ml_confidence = 0.5 WHERE ml_confidence IS NULL"
    )
    op.alter_column(
        "simulation_runs",
        "ml_prediction",
        existing_type=sa.String(length=10),
        nullable=False,
    )
    op.alter_column(
        "simulation_runs",
        "ml_confidence",
        existing_type=sa.Float(),
        nullable=False,
    )
