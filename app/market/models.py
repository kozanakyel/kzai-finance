"""What the market layer stores per day: prices, sentiment scores and the newspaper."""
from __future__ import annotations

import uuid as _uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


class DailyPrice(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    price_change_pct: float
    volatility: float


class NewsItem(BaseModel):
    date: date
    content: str


class DailySentiment(BaseModel):
    date: date
    politics_sentiment: float = 0.0
    fed_sentiment: float = 0.0
    trader_sentiment: float = 0.0
    asset_sentiment: float = 0.0
    overall_sentiment: float = 0.0
    raw_news: str = ""
    explanation: str = ""


class DailyNewspaper(BaseModel):
    """One day's multi-source newspaper for a symbol.

    Input data like ``NewsItem``/``DailySentiment`` — one per ``(symbol, date)``,
    upserted, NOT an append-only log. ``digest`` is what the simulation reads:
    one condensed entry per theme, ``None`` for a theme whose source failed or
    yielded nothing usable (never an invented placeholder). ``payload`` keeps the
    full raw ``NewspaperResult`` so any verdict driven by a headline stays
    auditable, and so a failed distillation can be retried from storage without
    paying for the searches again.
    """

    date: date
    generated_at: datetime
    digest: dict[str, Optional[str]] = Field(default_factory=dict)
    queries: dict = Field(default_factory=dict)
    payload: dict = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    sources_ok: int = 0
    sources_total: int = 0


class NewspaperHeadline(BaseModel):
    """A headline and deck for one section of one stored paper. Presentation only: the crowd
    never reads it. Append-only; ``paper_generated_at`` ties the row to the exact paper it was
    written from, so a re-created paper shows none of the old one's headlines. ``headline``
    is ``None`` when the section was empty or the check failed (``warning`` says why)."""

    id: _uuid.UUID = Field(default_factory=_uuid.uuid4)
    symbol: str                      # "GLOBAL" for the global edition, else the coin's desk
    paper_date: date
    section: str
    headline: Optional[str] = None
    deck: Optional[str] = None
    warning: Optional[str] = None
    paper_generated_at: datetime
    model: str = ""
    prompt_version: str = ""
    cost_usd: float = 0.0
    source: str = "daily_run"        # "daily_run" or "backfill"
    generated_at: datetime
