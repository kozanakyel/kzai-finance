"""Response shapes of the read-only API. Thin wrappers over the domain models.

Everything a client can see already lives in a stored row; these models only
choose which parts travel and add the one-line summaries the pages also show.
Nullable statistics stay ``null`` — the client renders ``n/a``, never 0.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.crowd.models import CrowdRunRecord
from app.evaluation.crowd_record import CrowdTrackRecord
from app.evaluation.scorecard import CrowdScorecard
from app.finance.models import FlowSplit


class Health(BaseModel):
    """Liveness only: the process answers. No database read (2026-10-26)."""
    status: str                          # always "ok" when it answers at all
    version: Optional[str] = None        # git sha when known
    server_time: datetime


class CrowdLatest(BaseModel):
    run: CrowdRunRecord
    verdict_line: str
    n_days_stored: int


class CrowdDayOut(BaseModel):
    run: CrowdRunRecord
    n_runs_stored: int
    market: dict[str, Any]
    sentiment: dict[str, Any]
    sections_present: list[str]
    people: list[dict[str, Any]]         # one row per person, journals, read, conviction and evidence included
    rule_check: dict[str, Any] | None = None   # None when not computed
    belief_line: Optional[str] = None    # None for a checklist population
    messages: list[dict[str, Any]] = Field(default_factory=list)   # The day's words
    flow_split: Optional[FlowSplit] = None   # own decisions and automatic orders; derived, so never inside ``run``


class EquitySeriesOut(BaseModel):
    dates: list[date]
    crowd_equity: list[float]
    buy_and_hold_equity: list[float]
    mm_equity: list[float]
    mm_fee_income: list[float]
    flow_ratios: list[float]
    closes: list[Optional[float]]


class CrowdRecordOut(BaseModel):
    record: CrowdTrackRecord
    is_credible: bool
    min_credible_sample: int
    equity: EquitySeriesOut


class ScorecardOut(BaseModel):
    """Every stored crowd, oldest first, scored the way a reader asks it:
    when the crowd picked a side, did the next close go that way."""
    symbol: str
    live_population: str                 # the crowd the daily pipeline writes now
    crowds: list[CrowdScorecard]


class PeopleOut(BaseModel):
    population: str
    symbol: str
    as_of: Optional[date] = None         # newest stored day behind the wallets
    people: list[dict[str, Any]]


class MessagesOut(BaseModel):
    """One day's posts, DMs and group messages. Words, never money."""

    population: str
    symbol: str
    date: date
    messages: list[dict[str, Any]]


class BeliefsOut(BaseModel):
    """Beliefs in a range, or every person's current set without one."""

    population: str
    symbol: str
    start: Optional[date] = None
    end: Optional[date] = None
    beliefs: list[dict[str, Any]]


class DayStoryOut(BaseModel):
    """One day's patterns, checked in code against the ledger: who chased the candle,
    who sold yesterday's buy lower today, who copied whom. Descriptions, not grades."""

    population: str
    symbol: str
    date: date
    story: dict[str, Any]


class ToolCallsOut(BaseModel):
    """The read-only tool calls behind one day's run. The query and the
    count travel; the stored result text (third-party snippets) does not."""

    population: str
    symbol: str
    date: date
    tool_calls: list[dict[str, Any]]


class AnchorOut(BaseModel):
    """One row of the tamper-evidence chain. ``root`` is sha256 of
    ``prev_root|public_hash|full_hash|sha256(manifest)`` and is the digest the row's
    OpenTimestamps proof timestamps. Canonical JSON and the rest: ``app/anchors/hashing.py``."""

    day: date                            # a genesis row carries the last day it covers
    public_hash: str                     # over the ``run`` object of /crowd/days, keeping manifest["run_keys"]
    full_hash: str                       # over every row stored for the day
    prev_root: str                       # the row before's root; 64 zeros for the first row
    root: str
    manifest: dict[str, Any]             # what was hashed: {"spec", "tables": {table: [column]}, "run_keys"}
    ots_status: str                      # "pending" until a Bitcoin attestation is in the proof, then "confirmed"
    bitcoin_height: int | None = None
    bitcoin_time: datetime | None = None   # when that block was mined (UTC), from a public block explorer
    created_at: datetime
    note: str | None = None


class AnchorsOut(BaseModel):
    population: str
    symbol: str
    anchors: list[AnchorOut]             # oldest first


class HeadlineOut(BaseModel):
    headline: str
    deck: Optional[str] = None


class NewspaperOut(BaseModel):
    date: date
    generated_at: datetime
    digest: dict[str, Optional[str]]
    sections_present: list[str]
    sources_ok: int
    sources_total: int
    warnings: list[str]
    # Per section: the headline and deck written from this paper, None for a section without
    # one (empty, or the check failed). None for a day with no headlines (before 2026-11-09).
    headlines: Optional[dict[str, Optional[HeadlineOut]]] = None
