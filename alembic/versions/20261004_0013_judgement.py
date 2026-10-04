"""Judgement (plan 019 stage 3): what people thought, beside what their money did.

``persona_days`` + ``read`` (bullish | bearish | unclear), ``conviction`` (light | normal |
heavy), ``evidence`` (JSONB, the validated items) and ``grounding_ok``; ``crowd_runs`` +
``belief_balance`` (equity-weighted bullish − bearish over everyone with a read),
``pent_up_buy_usd`` (equity of bulls who cannot buy) and ``pent_up_sell_usd`` (cash of
bears who cannot sell). All nullable: a checklist decision has no read, and a run with
no reads has no balance. The verdict column is untouched — belief is reported, never
counted as flow.

Revision ID: 20261004_0013
Revises: 20261004_0012
Create Date: 2026-10-04 16:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20261004_0013"
down_revision = "20261004_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("persona_days", sa.Column("read", sa.String(10), nullable=True))
    op.add_column("persona_days", sa.Column("conviction", sa.String(8), nullable=True))
    op.add_column("persona_days", sa.Column("evidence", JSONB(), nullable=True))
    op.add_column("persona_days", sa.Column("grounding_ok", sa.Boolean(), nullable=True))
    op.add_column("crowd_runs", sa.Column("belief_balance", sa.Float(), nullable=True))
    op.add_column("crowd_runs", sa.Column("pent_up_buy_usd", sa.Float(), nullable=True))
    op.add_column("crowd_runs", sa.Column("pent_up_sell_usd", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("crowd_runs", "pent_up_sell_usd")
    op.drop_column("crowd_runs", "pent_up_buy_usd")
    op.drop_column("crowd_runs", "belief_balance")
    op.drop_column("persona_days", "grounding_ok")
    op.drop_column("persona_days", "evidence")
    op.drop_column("persona_days", "conviction")
    op.drop_column("persona_days", "read")
