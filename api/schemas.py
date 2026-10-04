"""Response shapes of the read-only API. Thin wrappers over the domain models.

Everything a client can see already lives in a stored row; these models only
choose which parts travel and add the one-line summaries the pages also show.
Nullable statistics stay ``null`` — the client renders ``n/a``, never 0.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from ai.evaluation.crowd_record import CrowdTrackRecord
from core.domain.crowd import CrowdRunRecord


class SchemaState(BaseModel):
    code_head: Optional[str] = None      # newest alembic revision in the repo
    db_revision: Optional[str] = None    # alembic_version in the database
    in_sync: Optional[bool] = None


class Health(BaseModel):
    status: str                          # "ok" | "degraded"
    db_reachable: bool
    symbol: str
    population: str
    newest_day: Optional[date] = None
    n_days_stored: int = 0
    schema_state: SchemaState = Field(default_factory=SchemaState)
    version: Optional[str] = None        # git sha when known
    server_time: datetime


class CrowdLatest(BaseModel):
    run: CrowdRunRecord                  # payload carries the analyst note under "narrative"
    verdict_line: str
    n_days_stored: int


class CrowdDayOut(BaseModel):
    run: CrowdRunRecord
    n_runs_stored: int
    market: dict[str, Any]
    sentiment: dict[str, Any]
    narrative: dict[str, Any]
    has_note: bool
    sections_present: list[str]
    payoff_matrix: list[dict[str, Any]]
    people: list[dict[str, Any]]         # one row per person, journals, read, conviction and evidence included
    rule_check: dict[str, Any] | None = None   # plan 019 stage 0; None when not computed
    belief_line: Optional[str] = None    # plan 019 stage 3/7; None for a checklist population
    messages: list[dict[str, Any]] = Field(default_factory=list)   # plan 019 stage 5/7: the day's words


class EquitySeriesOut(BaseModel):
    dates: list[date]
    crowd_equity: list[float]
    buy_and_hold_equity: list[float]
    mm_equity: list[float]
    mm_fee_income: list[float]
    closes: list[Optional[float]]


class CrowdRecordOut(BaseModel):
    record: CrowdTrackRecord
    is_credible: bool
    min_credible_sample: int
    equity: EquitySeriesOut


class PeopleOut(BaseModel):
    population: str
    symbol: str
    as_of: Optional[date] = None         # newest stored day behind the wallets
    people: list[dict[str, Any]]


class MessagesOut(BaseModel):
    """Plan 019 stage 7: one day's posts, DMs and group messages. Words, never money."""

    population: str
    symbol: str
    date: date
    messages: list[dict[str, Any]]


class BeliefsOut(BaseModel):
    """Plan 019 stage 7: beliefs in a range, or every person's current set without one."""

    population: str
    symbol: str
    start: Optional[date] = None
    end: Optional[date] = None
    beliefs: list[dict[str, Any]]


class ToolCallsOut(BaseModel):
    """Plan 019 stage 4: the read-only tool calls behind one day's run. The query and the
    count travel; the stored result text (third-party snippets) does not."""

    population: str
    symbol: str
    date: date
    tool_calls: list[dict[str, Any]]


class NewspaperOut(BaseModel):
    date: date
    generated_at: datetime
    digest: dict[str, Optional[str]]
    sections_present: list[str]
    sources_ok: int
    sources_total: int
    warnings: list[str]
