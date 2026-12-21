"""anchor_starknet: SealRegistry publish attempts (sidecar).

Append-only ``anchors`` rows stay untouched. This table records each attempt to
publish a day's chain digest onto the immutable SealRegistry contract: network,
contract, transaction hash and status. Unique on (symbol, population_id, day,
network) so retries upsert cleanly.

Revision ID: 20261221_0028
Revises: 20261123_0027
Create Date: 2026-12-21 18:00:00
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261221_0028"
down_revision = "20261123_0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "anchor_starknet",
        sa.Column("symbol", sa.String(20), primary_key=True),
        sa.Column("population_id", sa.String(40), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("network", sa.String(16), primary_key=True),
        sa.Column("chain_root", sa.String(64), nullable=False),  # pragma: allowlist secret
        sa.Column("contract_address", sa.String(66), nullable=False),  # pragma: allowlist secret
        sa.Column("tx_hash", sa.String(66), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="submitted"),  # pragma: allowlist secret
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),  # pragma: allowlist secret
        sa.Column("updated_at", sa.DateTime(), nullable=False),  # pragma: allowlist secret
        if_not_exists=True,
    )
    op.create_index(
        "ix_anchor_starknet_status_network",
        "anchor_starknet",
        ["network", "status"],
        if_not_exists=True,
    )
    op.execute("ALTER TABLE anchor_starknet ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_anchor_starknet_status_network", table_name="anchor_starknet")
    op.drop_table("anchor_starknet")
