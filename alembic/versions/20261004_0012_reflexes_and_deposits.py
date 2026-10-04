"""Reflexes and the capital lifecycle (plan 019 stage 2).

``crowd_runs`` + ``deposits_usd`` (new cash today, never flow) and ``n_reflex_orders``
(orders a standing order or a schedule placed with no model call).
``persona_days`` + ``order_source`` (decision | reflex | schedule | asleep) and
``deposit_usd``. All with server defaults so the append-only history keeps its meaning:
every stored row was a decision with no deposit.

Revision ID: 20261004_0012
Revises: 20261004_0011
Create Date: 2026-10-04 14:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261004_0012"
down_revision = "20261004_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("crowd_runs", sa.Column("deposits_usd", sa.Float(), nullable=False, server_default="0"))
    op.add_column("crowd_runs", sa.Column("n_reflex_orders", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("persona_days", sa.Column("order_source", sa.String(10), nullable=False, server_default="decision"))
    op.add_column("persona_days", sa.Column("deposit_usd", sa.Float(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("persona_days", "deposit_usd")
    op.drop_column("persona_days", "order_source")
    op.drop_column("crowd_runs", "n_reflex_orders")
    op.drop_column("crowd_runs", "deposits_usd")
