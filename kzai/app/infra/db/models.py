"""ORM models for PostgreSQL persistence."""
from __future__ import annotations

import uuid as _uuid
from datetime import date, datetime

from sqlalchemy import UUID as SAUUID
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.db.base import Base


class PriceORM(Base):
    __tablename__ = "prices"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    high: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    low: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    close: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    volume: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    price_change_pct: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    volatility: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret

    __table_args__ = (Index("ix_prices_symbol_date", "symbol", "date"),)


class SentimentORM(Base):
    __tablename__ = "sentiments"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    politics_sentiment: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    fed_sentiment: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    trader_sentiment: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    asset_sentiment: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    overall_sentiment: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    raw_news: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")  # pragma: allowlist secret

    __table_args__ = (Index("ix_sentiments_symbol_date", "symbol", "date"),)


class DailyNewspaperORM(Base):
    """Daily multi-source newspaper.

    A per-day INPUT table like `prices`/`news`/`sentiments`: composite
    `(symbol, date)` PK, upsert-on-conflict. Not append-only — re-creating a
    day's paper overwrites it.
    """

    __tablename__ = "daily_newspapers"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    # {theme: condensed text | None} — None = source failed / nothing usable.
    digest = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    queries = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    # Full NewspaperResult dump: audit trail + re-distillation source.
    payload = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    warnings = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    sources_ok: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    sources_total: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret

    __table_args__ = (Index("ix_daily_newspapers_symbol_date", "symbol", "date"),)


class NewspaperHeadlineORM(Base):
    """Append-only headlines for the sections of a stored paper. Presentation only."""

    __tablename__ = "newspaper_headlines"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    paper_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    section: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)
    deck: Mapped[str | None] = mapped_column(Text, nullable=True)
    warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    paper_generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    model: Mapped[str] = mapped_column(String(64), nullable=False, default="")  # pragma: allowlist secret
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")  # pragma: allowlist secret
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)  # pragma: allowlist secret
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="daily_run")  # pragma: allowlist secret
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (Index("ix_newspaper_headlines_day", "symbol", "paper_date"),)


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
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    final_short_term_bias: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    final_medium_term_bias: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    final_confidence: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret

    total_buy_pressure: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    total_sell_pressure: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    total_hold_percentage: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    weighted_capital_flow: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    dominant_emotion: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    net_market_bias: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret

    # Nullable by design: an unmeasured statistic stays NULL, never 0.0.
    herding_intensity: Mapped[float | None] = mapped_column(Float, nullable=True)
    herding_direction: Mapped[float | None] = mapped_column(Float, nullable=True)
    capital_weighted_herding: Mapped[float | None] = mapped_column(Float, nullable=True)

    latest_price: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret

    payload = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_simulation_runs_symbol_date", "symbol", "simulation_date"),
    )



class PersonaORM(Base):
    """Who exists in a population. Per-population upsert table."""

    __tablename__ = "personas"

    population_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    persona_code: Mapped[str] = mapped_column(String(16), primary_key=True)
    archetype: Mapped[str] = mapped_column(String(30), nullable=False)  # pragma: allowlist secret
    model_provider: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    model: Mapped[str] = mapped_column(String(60), nullable=False)  # pragma: allowlist secret
    reasoning_effort: Mapped[str | None] = mapped_column(String(12), nullable=True)
    traits = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    reads = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    sees_whale_alert: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)  # pragma: allowlist secret
    sees_retail_chatter: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)  # pragma: allowlist secret
    initial_cash_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    initial_asset_fraction: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    # Home folder. NULL for people minted before folders existed.
    subtype: Mapped[str | None] = mapped_column(String(40), nullable=True)
    home_path: Mapped[str | None] = mapped_column(String(120), nullable=True)
    card_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)



class CrowdRunORM(Base):
    """Append-only crowd run log. Same contract as `simulation_runs`:
    UUID PK, non-unique `(symbol, simulation_date)` index, never rewritten."""

    __tablename__ = "crowd_runs"

    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    mode: Mapped[str] = mapped_column(String(10), nullable=False)  # pragma: allowlist secret
    close: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret

    n_personas: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_called: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_fallback: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    # Orders placed by standing orders / schedules, and new cash today.
    n_reflex_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # pragma: allowlist secret
    deposits_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")  # pragma: allowlist secret

    buy_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    sell_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    net_flow_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    gross_flow_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    crowd_equity_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    flow_ratio: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    activity_ratio: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret

    heads_buy: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    heads_sell: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    heads_hold: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    heads_asleep: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # pragma: allowlist secret
    headcount_herding: Mapped[float | None] = mapped_column(Float, nullable=True)
    capital_herding: Mapped[float | None] = mapped_column(Float, nullable=True)
    crowd_implied_move_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    verdict: Mapped[str] = mapped_column(String(10), nullable=False)  # pragma: allowlist secret
    verdict_margin: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    # Belief beside the verdict, nullable when nobody gave a read.
    belief_balance: Mapped[float | None] = mapped_column(Float, nullable=True)
    pent_up_buy_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    pent_up_sell_usd: Mapped[float | None] = mapped_column(Float, nullable=True)

    mm_inventory_units: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    mm_cash_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    mm_equity_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    mm_fee_income_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    trap_side: Mapped[str | None] = mapped_column(String(16), nullable=True)   # null since 2026-11-23

    cost_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    forced_flows = mapped_column(JSONB, nullable=True)                         # null since 2026-11-23
    warnings = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    payload = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_crowd_runs_symbol_date", "symbol", "simulation_date"),
        Index("ix_crowd_runs_population_date", "population_id", "simulation_date"),
    )


class PersonaDayORM(Base):
    """One persona on one run day. Append-only; a persona's current
    state is its latest row."""

    __tablename__ = "persona_days"

    id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4
    )
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False  # pragma: allowlist secret
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    archetype: Mapped[str] = mapped_column(String(30), nullable=False)  # pragma: allowlist secret
    model: Mapped[str] = mapped_column(String(60), nullable=False)  # pragma: allowlist secret

    action: Mapped[str] = mapped_column(String(6), nullable=False)  # pragma: allowlist secret
    trigger: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    is_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False)  # pragma: allowlist secret
    # Decision | reflex | schedule | asleep; cash that arrived today.
    order_source: Mapped[str] = mapped_column(String(10), nullable=False, default="decision", server_default="decision")  # pragma: allowlist secret
    deposit_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")  # pragma: allowlist secret
    # The judgement fields, NULL for a checklist or reflex row.
    read: Mapped[str | None] = mapped_column(String(10), nullable=True)
    outlook_tomorrow: Mapped[str | None] = mapped_column(String(16), nullable=True)
    outlook_week: Mapped[str | None] = mapped_column(String(8), nullable=True)
    conviction: Mapped[str | None] = mapped_column(String(8), nullable=True)
    evidence = mapped_column(JSONB, nullable=True)
    grounding_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    n_tool_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # pragma: allowlist secret
    round: Mapped[str | None] = mapped_column(String(8), nullable=True)
    order_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    order_units: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    cash_after: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    units_after: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    equity_after: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    unrealized_pnl_pct_after: Mapped[float | None] = mapped_column(Float, nullable=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # pragma: allowlist secret
    latency_s: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False)  # pragma: allowlist secret

    state_before = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    decision = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    order_detail = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    state_after = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_persona_days_run", "run_id"),
        Index("ix_persona_days_persona_date", "population_id", "persona_code", "simulation_date"),
    )


class CrowdRunAuditORM(Base):
    """Derived per-run audit: how much of a run a fixed rule
    table reproduces, and who could trade at all.

    Unlike ``crowd_runs`` this is recomputable from stored rows, so it is upserted
    on ``(run_id, rule_version)``: a recompute is the same number, never a rewrite
    of history. ``details`` holds one ``PersonaRuleAudit`` per person.
    """

    __tablename__ = "crowd_run_audits"

    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), primary_key=True
    )
    rule_version: Mapped[str] = mapped_column(String(10), primary_key=True)
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    computed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    n_people: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_evaluated: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_match: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    match_share: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_judgement: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_rule_trades: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_llm_trades: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_can_buy: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    n_can_sell: Mapped[int] = mapped_column(Integer, nullable=False)  # pragma: allowlist secret
    cash_share: Mapped[float | None] = mapped_column(Float, nullable=True)
    details = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_crowd_run_audits_population_date", "population_id", "simulation_date"),
    )


class PersonaToolCallORM(Base):
    """Append-only log of the read-only tool calls a person made while deciding.
    A replay reads ``result`` for ``web_search`` instead of searching again."""

    __tablename__ = "persona_tool_calls"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=True
    )   # null for a call made at a wake-up: a wake belongs to no run
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    called_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    tool: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    arguments = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    result: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")  # pragma: allowlist secret
    n_results: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # pragma: allowlist secret
    n_dropped_after_close: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # pragma: allowlist secret
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")  # pragma: allowlist secret
    provider: Mapped[str | None] = mapped_column(String(20), nullable=True)   # web_search source

    __table_args__ = (
        Index("ix_persona_tool_calls_run", "run_id"),
        Index("ix_persona_tool_calls_persona_date", "population_id", "persona_code", "simulation_date"),
    )


class PersonaStopViewORM(Base):
    """Append-only opinions of people whose stop sold for them that night, asked after the run
    was stored. Never an order: nothing that builds a prompt or a wallet reads this table."""

    __tablename__ = "persona_stop_views"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)
    archetype: Mapped[str] = mapped_column(String(30), nullable=False)
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    rule: Mapped[str] = mapped_column(String(24), nullable=False)
    would_have_looked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    wallet = mapped_column(JSONB, nullable=False)
    decision = mapped_column(JSONB, nullable=False)
    tool_calls = mapped_column(JSONB, nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    latency_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        Index("ix_persona_stop_views_run", "run_id"),
        Index("ix_persona_stop_views_population_date", "population_id", "symbol", "simulation_date"),
    )


class PersonaRelationORM(Base):
    """Append-only changes in who reads whom: a follow or an unfollow with the
    person's own reason. Today's follows = the seed lists + every earlier row."""

    __tablename__ = "persona_relations"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID | None] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=True
    )                                           # None for a change made at a wake-up
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    other_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_persona_relations_run", "run_id"),
        Index("ix_persona_relations_population_date", "population_id", "symbol", "simulation_date"),
    )


class PersonaMessageORM(Base):
    """Append-only posts, DMs and group messages: the feed the next
    round and the next day read. Words, never money."""

    __tablename__ = "persona_messages"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False  # pragma: allowlist secret
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    round: Mapped[str] = mapped_column(String(8), nullable=False)  # pragma: allowlist secret
    sender: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    kind: Mapped[str] = mapped_column(String(6), nullable=False)  # pragma: allowlist secret
    recipient: Mapped[str | None] = mapped_column(String(40), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    reply_to: Mapped[_uuid.UUID | None] = mapped_column(SAUUID(as_uuid=True), nullable=True)
    grounded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_persona_messages_run", "run_id"),
        Index("ix_persona_messages_population_date", "population_id", "simulation_date"),
    )


class PersonaWakeORM(Base):
    """Append-only wake-ups: who looked, their mood, what they did and wrote. Words only."""

    __tablename__ = "persona_wakes"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    slot: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    local_time: Mapped[str] = mapped_column(String(8), nullable=False, default="")  # pragma: allowlist secret
    doing: Mapped[str] = mapped_column(Text, nullable=False, default="")  # pragma: allowlist secret
    looked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)  # pragma: allowlist secret
    mood: Mapped[str] = mapped_column(String(16), nullable=False, default="")  # pragma: allowlist secret
    action: Mapped[str] = mapped_column(String(24), nullable=False, default="")  # pragma: allowlist secret
    probabilities: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)  # pragma: allowlist secret
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")  # pragma: allowlist secret
    expected: Mapped[str | None] = mapped_column(String(8), nullable=True)
    post: Mapped[str | None] = mapped_column(Text, nullable=True)
    dms: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)  # pragma: allowlist secret
    follow: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    unfollow: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    answered_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")  # pragma: allowlist secret
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # pragma: allowlist secret
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # pragma: allowlist secret
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_persona_wakes_day", "population_id", "symbol", "simulation_date", "slot"),
    )


class SocietyMemoryORM(Base):
    """Append-only memory of the society: the days it talks about and its months."""

    __tablename__ = "society_memories"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False  # pragma: allowlist secret
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    kind: Mapped[str] = mapped_column(String(8), nullable=False)  # pragma: allowlist secret
    period_start: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    period_end: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    text: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    facts: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_society_memories_run", "run_id"),
        Index("ix_society_memories_period", "population_id", "symbol", "period_end"),
    )


class PersonMemoryORM(Base):
    """Append-only memories a person wrote of their own week or month. Nothing is deleted."""

    __tablename__ = "person_memories"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False  # pragma: allowlist secret
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    kind: Mapped[str] = mapped_column(String(8), nullable=False)  # pragma: allowlist secret
    period_start: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    period_end: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    text: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_person_memories_run", "run_id"),
        Index("ix_person_memories_persona_period", "population_id", "symbol", "persona_code", "period_end"),
    )


class PersonaBeliefORM(Base):
    """Append-only beliefs from the Sunday reflection. Words that enter
    the prompt stack; the newest reflection date per person is their current set."""

    __tablename__ = "persona_beliefs"

    id: Mapped[_uuid.UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=_uuid.uuid4)
    run_id: Mapped[_uuid.UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("crowd_runs.run_id", ondelete="CASCADE"), nullable=False  # pragma: allowlist secret
    )
    population_id: Mapped[str] = mapped_column(String(40), nullable=False)  # pragma: allowlist secret
    persona_code: Mapped[str] = mapped_column(String(16), nullable=False)  # pragma: allowlist secret
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # pragma: allowlist secret
    simulation_date: Mapped[date] = mapped_column(Date, nullable=False)  # pragma: allowlist secret
    text: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    from_fact: Mapped[str] = mapped_column(Text, nullable=False)  # pragma: allowlist secret
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret

    __table_args__ = (
        Index("ix_persona_beliefs_run", "run_id"),
        Index("ix_persona_beliefs_persona_date", "population_id", "persona_code", "simulation_date"),
    )


class AnchorORM(Base):
    """Tamper evidence: one row per crowd day, chained to the row before it and
    timestamped on Bitcoin through OpenTimestamps. Append-only: the hashes of a row are
    never rewritten; only the proof columns (``ots_*``, ``bitcoin_height``) move, once,
    from pending to confirmed."""

    __tablename__ = "anchors"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    population_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    public_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # pragma: allowlist secret
    full_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # pragma: allowlist secret
    prev_root: Mapped[str] = mapped_column(String(64), nullable=False)  # pragma: allowlist secret
    root: Mapped[str] = mapped_column(String(64), nullable=False)  # pragma: allowlist secret
    # What was hashed (tables, columns, run keys), so an old day is verified with its own recipe.
    manifest = mapped_column(JSONB, nullable=False)  # pragma: allowlist secret
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    # The serialized .ots file for ``root``. NULL while no calendar could be reached.  # pragma: allowlist secret
    ots_proof: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    ots_status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending", server_default="pending")  # pragma: allowlist secret
    ots_upgraded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    bitcoin_height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class AnchorStarknetORM(Base):
    """Sidecar log of SealRegistry publishes. Never rewrites ``anchors`` hashes."""

    __tablename__ = "anchor_starknet"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    population_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    network: Mapped[str] = mapped_column(String(16), primary_key=True)
    chain_root: Mapped[str] = mapped_column(String(64), nullable=False)  # pragma: allowlist secret
    contract_address: Mapped[str] = mapped_column(String(66), nullable=False)  # pragma: allowlist secret
    tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="submitted", server_default="submitted")  # pragma: allowlist secret
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # pragma: allowlist secret
