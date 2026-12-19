"""Studio members: the owner and invited guests, and whose chats, memory and research are whose.

``studio_members`` holds the waitlist and the guests the owner approved (each with a one-time trial budget).
Chats, memory items, research sources and research notes get ``member_id``. Rows from before this revision
have none; Studio gives them to the owner the first time it starts (app/studio/members.py, ensure_owner).

Revision ID: 0008
Revises: 0007
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OWNED = (("conversations", "SET NULL"), ("memory_items", "CASCADE"), ("research_sources", "CASCADE"), ("research_notes", "CASCADE"))


def upgrade() -> None:
    op.create_table(
        "studio_members",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("name", sa.String(120)),
        sa.Column("role", sa.String(16), nullable=False, server_default="guest"),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("budget_usd", sa.Float),
        sa.Column("note", sa.Text),
        sa.Column("source", sa.String(16), nullable=False, server_default="waitlist"),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("owner_mailed_at", sa.DateTime(timezone=True)),
        sa.Column("acked_at", sa.DateTime(timezone=True)),
        sa.Column("welcomed_at", sa.DateTime(timezone=True)),
        sa.Column("exhausted_at", sa.DateTime(timezone=True)),
        sa.Column("access_synced_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_studio_members_status", "studio_members", ["status"])
    for table, on_delete in OWNED:
        op.add_column(table, sa.Column("member_id", sa.Integer, sa.ForeignKey("studio_members.id", ondelete=on_delete)))
        op.create_index(f"ix_{table}_member_id", table, ["member_id"])


def downgrade() -> None:
    for table, _ in OWNED:
        op.drop_index(f"ix_{table}_member_id", table_name=table)
        op.drop_column(table, "member_id")
    op.drop_index("ix_studio_members_status", table_name="studio_members")
    op.drop_table("studio_members")
