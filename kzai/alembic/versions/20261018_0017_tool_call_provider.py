"""Treg stage 3: ``persona_tool_calls.provider``, the source that served a web search.

Each person searches through their own fixed provider first (``persona.yaml`` →
``tools.web_search.provider``), then Tavily, TinyFish and Keenable. The column names the
rung whose results were shown, so a source's effect on decisions can be measured. Nullable:
older rows (all Tavily) and non-search tools carry none.

Revision ID: 20261018_0017
Revises: 20261004_0016
Create Date: 2026-10-18 22:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261018_0017"
down_revision = "20261004_0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("persona_tool_calls", sa.Column("provider", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("persona_tool_calls", "provider")
