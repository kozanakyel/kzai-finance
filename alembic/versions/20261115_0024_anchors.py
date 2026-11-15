"""Anchors: tamper evidence for the stored crowd days.

``anchors``: one row per (symbol, population, day) with the day's two fingerprints, the
manifest that says what was hashed, the root that chains it to the row before, and the
OpenTimestamps proof that puts that root on Bitcoin. Append-only: the hashes are never rewritten; only ``ots_proof``, ``ots_status``,
``ots_upgraded_at`` and ``bitcoin_height`` are upgraded when the calendar's transaction
confirms. RLS on with no policies.

``DataStore.initialize()`` runs ``create_all``, so a process started on the new code may
have created the table before this migration runs: it is created only when missing.

Revision ID: 20261115_0024
Revises: 20261110_0023
Create Date: 2026-11-15 12:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261115_0024"
down_revision = "20261110_0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "anchors",
        sa.Column("symbol", sa.String(20), primary_key=True),
        sa.Column("population_id", sa.String(40), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("public_hash", sa.String(64), nullable=False),
        sa.Column("full_hash", sa.String(64), nullable=False),
        sa.Column("prev_root", sa.String(64), nullable=False),
        sa.Column("root", sa.String(64), nullable=False),
        sa.Column("manifest", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("ots_proof", sa.LargeBinary(), nullable=True),
        sa.Column("ots_status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("ots_upgraded_at", sa.DateTime(), nullable=True),
        sa.Column("bitcoin_height", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        if_not_exists=True,
    )
    op.execute("ALTER TABLE anchors ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("anchors")
