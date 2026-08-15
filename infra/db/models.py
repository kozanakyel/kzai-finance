"""ORM models for PostgreSQL persistence."""
from __future__ import annotations

import uuid as _uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Date, DateTime, Float, Index, Integer, String, Text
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


class DailyNewspaperORM(Base):
    """Daily multi-source newspaper (plan 014).

    A per-day INPUT table like `prices`/`news`/`sentiments`: composite
    `(symbol, date)` PK, upsert-on-conflict. Not append-only — re-creating a
    day's paper overwrites it.
    """

    __tablename__ = "daily_newspapers"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # {theme: condensed text | None} — None = source failed / nothing usable.
    digest = mapped_column(JSONB, nullable=False)
    queries = mapped_column(JSONB, nullable=False)
    # Full NewspaperResult dump: audit trail + re-distillation source.
    payload = mapped_column(JSONB, nullable=False)
    warnings = mapped_column(JSONB, nullable=False)
    sources_ok: Mapped[int] = mapped_column(Integer, nullable=False)
    sources_total: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (Index("ix_daily_newspapers_symbol_date", "symbol", "date"),)


class SimulationORM(Base):
    """Append-only simulation run log.

    Unlike `prices` / `news` / `sentiments`, this table is **not** keyed by
    `(symbol, date)`. The PK is a per-run UUID and the `(symbol, simulation_date)`
    index is deliberately NON-UNIQUE, so re-running a day appends a row instead of
    overwriting the earlier verdict. Do not "fix" this into a composite PK — the
    whole credibility of the track record rests on history being immutable.
    """

    __tablename__ = "simulation_runs"

    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(40), nullable=False)

    final_short_term_bias: Mapped[str] = mapped_column(String(20), nullable=False)
    final_medium_term_bias: Mapped[str] = mapped_column(String(20), nullable=False)
    final_confidence: Mapped[float] = mapped_column(Float, nullable=False)

    total_buy_pressure: Mapped[float] = mapped_column(Float, nullable=False)
    total_sell_pressure: Mapped[float] = mapped_column(Float, nullable=False)
    total_hold_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    weighted_capital_flow: Mapped[float] = mapped_column(Float, nullable=False)
    dominant_emotion: Mapped[str] = mapped_column(String(20), nullable=False)
    net_market_bias: Mapped[str] = mapped_column(String(20), nullable=False)

    # Nullable by design: an unmeasured statistic stays NULL, never 0.0.
    herding_intensity: Mapped[float | None] = mapped_column(Float, nullable=True)
    herding_direction: Mapped[float | None] = mapped_column(Float, nullable=True)
    capital_weighted_herding: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Also nullable by design: a run with no XGBoost prediction to echo stores
    # NULL. A fabricated "NEUTRAL" here would be scored as a real forecast by the
    # track record's XGBoost baseline (it was, for engine-numeric-v1/v2).
    ml_prediction: Mapped[str | None] = mapped_column(String(10), nullable=True)
    ml_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    latest_price: Mapped[float] = mapped_column(Float, nullable=False)

    payload = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_simulation_runs_symbol_date", "symbol", "simulation_date"),
    )


class CalibrationORM(Base):
    """Append-only GA calibration run log — RETAINED, NO LONGER WRITTEN.

    The genetic algorithm was removed on 2026-08-15 (see
    `docs/notes/2026-08-14-reality-audit.md`). This model is kept so the table
    and its two historical rows survive — the README cites the NOT MET verdict
    they hold — and so Alembic autogenerate does not propose dropping a table
    that still exists. No application code reads or writes it.

    Same shape of guarantee as `simulation_runs`: the PK is a per-run UUID and the
    `(symbol, calibration_date)` index is deliberately NON-UNIQUE, so re-calibrating
    appends a row instead of overwriting the earlier verdict. Do not "fix" this into
    a composite PK — a MET/NOT-MET history that can be rewritten proves nothing.
    """

    __tablename__ = "calibration_runs"

    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    calibration_date: Mapped[date] = mapped_column(Date, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    calibrator_version: Mapped[str] = mapped_column(String(40), nullable=False)

    source: Mapped[str] = mapped_column(String(40), nullable=False)
    window: Mapped[int] = mapped_column(Integer, nullable=False)
    holdout: Mapped[int] = mapped_column(Integer, nullable=False)
    closes_loaded: Mapped[int] = mapped_column(Integer, nullable=False)
    elapsed_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    ga_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    engine_seed: Mapped[int] = mapped_column(Integer, nullable=False)

    best_fitness: Mapped[float] = mapped_column(Float, nullable=False)
    default_fitness: Mapped[float] = mapped_column(Float, nullable=False)
    calibrated_oos_fitness: Mapped[float] = mapped_column(Float, nullable=False)
    default_oos_fitness: Mapped[float] = mapped_column(Float, nullable=False)

    verdict: Mapped[str] = mapped_column(String(10), nullable=False)
    # outputs/calibration/<run_dir> directory name — the file<->DB join key.
    run_dir: Mapped[str | None] = mapped_column(String(80), nullable=True)

    best_params = mapped_column(JSONB, nullable=False)
    payload = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_calibration_runs_symbol_date", "symbol", "calibration_date"),
    )


class VectorORM(Base):
    __tablename__ = "vector_databases"

    id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1536), nullable=True)
    metadata_field = mapped_column("metadata", JSONB, nullable=True)

