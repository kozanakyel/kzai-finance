"""Initial PostgreSQL schema for market pipeline.

Revision ID: 20260209_0001
Revises:
Create Date: 2026-02-09 21:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260209_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prices",
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.Column("buy_volume", sa.Float(), nullable=False),
        sa.Column("sell_volume", sa.Float(), nullable=False),
        sa.Column("price_change_pct", sa.Float(), nullable=False),
        sa.Column("volatility", sa.Float(), nullable=False),
        sa.Column("buy_sell_ratio", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("symbol", "date"),
    )
    op.create_index("ix_prices_symbol_date", "prices", ["symbol", "date"], unique=False)

    op.create_table(
        "news",
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("symbol", "date"),
    )
    op.create_index("ix_news_symbol_date", "news", ["symbol", "date"], unique=False)

    op.create_table(
        "sentiments",
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("politics_sentiment", sa.Float(), nullable=False),
        sa.Column("fed_sentiment", sa.Float(), nullable=False),
        sa.Column("trader_sentiment", sa.Float(), nullable=False),
        sa.Column("bitcoin_sentiment", sa.Float(), nullable=False),
        sa.Column("overall_sentiment", sa.Float(), nullable=False),
        sa.Column("raw_news", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("symbol", "date"),
    )
    op.create_index(
        "ix_sentiments_symbol_date",
        "sentiments",
        ["symbol", "date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_sentiments_symbol_date", table_name="sentiments")
    op.drop_table("sentiments")
    op.drop_index("ix_news_symbol_date", table_name="news")
    op.drop_table("news")
    op.drop_index("ix_prices_symbol_date", table_name="prices")
    op.drop_table("prices")

