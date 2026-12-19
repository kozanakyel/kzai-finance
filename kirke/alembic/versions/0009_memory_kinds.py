"""Memory kinds for the automatic memory step: profile (who the member is, how they work) and open (asked, not done).

Revision ID: 0009
Revises: 0008
"""
from __future__ import annotations

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

OLD = "kind IN ('fact','preference','decision','finding','hypothesis')"
NEW = "kind IN ('fact','preference','decision','finding','hypothesis','profile','open')"


def upgrade() -> None:
    op.drop_constraint("ck_memory_items_kind", "memory_items", type_="check")
    op.create_check_constraint("ck_memory_items_kind", "memory_items", NEW)


def downgrade() -> None:
    op.execute("UPDATE memory_items SET kind = 'fact' WHERE kind IN ('profile', 'open')")
    op.drop_constraint("ck_memory_items_kind", "memory_items", type_="check")
    op.create_check_constraint("ck_memory_items_kind", "memory_items", OLD)
