"""Persona home folders (plan 019 stage 1): ``personas`` + subtype, home_path, card_hash.

Who a person is now lives in git (``ai/prompts/simulation/personas/<population>/<CODE>/``)
and ``personas-sync`` upserts each folder into this table. The three columns say which
sub-type the person is, which folder they came from and which version of their card
was synced. All nullable: a population minted from the RNG stream before folders
existed keeps NULLs until it is synced. Traits, reads and wallets stay where they are.

Revision ID: 20261004_0011
Revises: 20261004_0010
Create Date: 2026-10-04 12:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261004_0011"
down_revision = "20261004_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("personas", sa.Column("subtype", sa.String(40), nullable=True))
    op.add_column("personas", sa.Column("home_path", sa.String(120), nullable=True))
    op.add_column("personas", sa.Column("card_hash", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("personas", "card_hash")
    op.drop_column("personas", "home_path")
    op.drop_column("personas", "subtype")
