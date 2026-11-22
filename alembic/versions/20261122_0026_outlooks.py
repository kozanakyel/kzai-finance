"""What people expect next: the close's outlook and the wake-up's expectation.

Since 2026-11-22 the close asks each person what they expect for tomorrow and the week
(``app/people/outlook.py``). The full answer stays in ``persona_days.decision``; these columns
carry the two calls so they can be counted and scored without reading the JSON, and
``persona_wakes.expected`` keeps the call made between two closes. Older rows stay null.

Revision ID: 20261122_0026
Revises: 20261121_0025
Create Date: 2026-11-22 10:00:00
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261122_0026"
down_revision = "20261121_0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("persona_days", sa.Column("outlook_tomorrow", sa.String(8), nullable=True))
    op.add_column("persona_days", sa.Column("outlook_week", sa.String(8), nullable=True))
    op.add_column("persona_wakes", sa.Column("expected", sa.String(8), nullable=True))


def downgrade() -> None:
    op.drop_column("persona_wakes", "expected")
    op.drop_column("persona_days", "outlook_week")
    op.drop_column("persona_days", "outlook_tomorrow")
