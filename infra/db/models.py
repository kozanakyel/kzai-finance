"""ORM models for PostgreSQL persistence."""
from __future__ import annotations

import uuid as _uuid
from datetime import date

from pgvector.sqlalchemy import Vector
from sqlalchemy import Date, Float, Index, String, Text
from sqlalchemy import UUID as SAUUID
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from infra.db.base import Base


class PriceORM(Base):
    __tablename__ = "prices"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=False)
    buy_volume: Mapped[float] = mapped_column(Float, nullable=False)
    sell_volume: Mapped[float] = mapped_column(Float, nullable=False)
    price_change_pct: Mapped[float] = mapped_column(Float, nullable=False)
    volatility: Mapped[float] = mapped_column(Float, nullable=False)
    buy_sell_ratio: Mapped[float] = mapped_column(Float, nullable=False)

    __table_args__ = (Index("ix_prices_symbol_date", "symbol", "date"),)


class NewsORM(Base):
    __tablename__ = "news"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    __table_args__ = (Index("ix_news_symbol_date", "symbol", "date"),)


class SentimentORM(Base):
    __tablename__ = "sentiments"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    politics_sentiment: Mapped[float] = mapped_column(Float, nullable=False)
    fed_sentiment: Mapped[float] = mapped_column(Float, nullable=False)
    trader_sentiment: Mapped[float] = mapped_column(Float, nullable=False)
    bitcoin_sentiment: Mapped[float] = mapped_column(Float, nullable=False)
    overall_sentiment: Mapped[float] = mapped_column(Float, nullable=False)
    raw_news: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (Index("ix_sentiments_symbol_date", "symbol", "date"),)


class VectorORM(Base):
    __tablename__ = "vector_databases"

    id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1536), nullable=True)
    metadata_field = mapped_column("metadata", JSONB, nullable=True)

