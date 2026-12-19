"""The research agent's store: what it read (research_sources) and what it found (research_notes).

Full texts live here instead of in the model's context; both tables are full-text searchable.

Revision ID: 0007
Revises: 0006
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("url", sa.Text),
        sa.Column("title", sa.Text),
        sa.Column("kind", sa.String(20), nullable=False, server_default="web"),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("chars", sa.Integer, nullable=False, server_default="0"),
        sa.Column("conversation_id", sa.Integer),
        sa.Column("tsv", postgresql.TSVECTOR,
                  sa.Computed("to_tsvector('simple'::regconfig, coalesce(title, '') || ' ' || text)", persisted=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_research_sources_tsv", "research_sources", ["tsv"], postgresql_using="gin")
    op.create_index("ix_research_sources_url", "research_sources", ["url"])
    op.create_table(
        "research_notes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("source_ids", postgresql.ARRAY(sa.Integer), nullable=False, server_default="{}"),
        sa.Column("tags", postgresql.ARRAY(sa.String(40)), nullable=False, server_default="{}"),
        sa.Column("recalls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_recalled_at", sa.DateTime(timezone=True)),
        sa.Column("tsv", postgresql.TSVECTOR,
                  sa.Computed("to_tsvector('simple'::regconfig, question || ' ' || text)", persisted=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_research_notes_tsv", "research_notes", ["tsv"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_table("research_notes")
    op.drop_table("research_sources")
