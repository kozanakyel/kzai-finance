"""Kirke Studio: what Kirke keeps across chats, and the summaries of long chats.

    memory_items            facts, preferences, decisions, findings, hypotheses; full-text searchable
    conversation_summaries  turns 1..upto_seq of a chat, summarised (Studio's compaction)

The old ``memories`` rows are copied in as kind fact; the table stays for ``main.py chat``.

Revision ID: 0005
Revises: 0004
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "memory_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("kind", sa.String(20), nullable=False, server_default="fact"),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("tags", postgresql.ARRAY(sa.String(40)), nullable=False, server_default="{}"),
        sa.Column("evidence", sa.Text),
        sa.Column("pinned", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("conversation_id", sa.Integer, sa.ForeignKey("conversations.id", ondelete="SET NULL")),
        sa.Column("tsv", postgresql.TSVECTOR,
                  sa.Computed("to_tsvector('simple'::regconfig, text)",
                              persisted=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("forgotten_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("kind IN ('fact','preference','decision','finding','hypothesis')", name="ck_memory_items_kind"),
    )
    op.create_index("ix_memory_items_tsv", "memory_items", ["tsv"], postgresql_using="gin")
    op.execute("INSERT INTO memory_items (kind, text, conversation_id, created_at, forgotten_at, evidence) "
               "SELECT 'fact', text, conversation_id, created_at, forgotten_at, 'owner' FROM memories")
    op.create_table(
        "conversation_summaries",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("conversation_id", sa.Integer, sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("upto_seq", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("cost", postgresql.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_conversation_summaries_conv", "conversation_summaries", ["conversation_id", "upto_seq"])


def downgrade() -> None:
    op.drop_table("conversation_summaries")
    op.drop_index("ix_memory_items_tsv", table_name="memory_items")
    op.drop_table("memory_items")
