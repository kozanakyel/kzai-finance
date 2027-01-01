"""The working state of one run. The run code creates it; every agent's tools share it.

It is the ``deps`` of the main agent, the chat agent, the desks, the writers and the editor: one evidence log,
one cost bill, one fact pool, one set of charts, one store. ``current_run`` lets plain source code
reach the run's memo without being handed the state.
"""
from __future__ import annotations

import asyncio
import contextvars
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any, Literal

from app.agents.desks.types import DeskReport
from app.config.settings import settings
from app.documents.types import ChartRef, Section, Tier
from app.evidence.log import EvidenceLog
from app.infra.llm.models import RunCost
from app.infra.storage.base import FileStore
from app.shared.errors import BudgetExceeded

if TYPE_CHECKING:
    from app.crowd.record import Record

current_run: contextvars.ContextVar["RunState | None"] = contextvars.ContextVar("kirke_current_run", default=None)


@dataclass
class RunState:
    run_id: int
    kind: Literal["weekly", "answer", "chat", "studio"]
    today: date
    window_start: date
    window_end: date
    log: EvidenceLog
    store: FileStore
    question: str | None = None
    guard: dict[str, Any] | None = None
    instructions: str | None = None             # the owner's own words about this run, if any
    tier: Tier | None = None
    days: list[dict[str, Any]] = field(default_factory=list)       # KZAI days (kzai_days payloads), oldest first
    cost: RunCost = field(default_factory=RunCost)
    cost_cap_usd: float = settings.run_cost_cap_usd
    max_searches: int = settings.max_searches
    searches_used: int = 0
    memo: dict[str, asyncio.Future] = field(default_factory=dict)  # every source call of the run, made once
    fact_pool: dict[str, DeskReport] = field(default_factory=dict)  # desk name -> its latest report
    sections: dict[str, Section] = field(default_factory=dict)     # section id -> its latest text
    charts: dict[str, ChartRef] = field(default_factory=dict)      # chart id -> the chart
    chart_svgs: dict[str, str] = field(default_factory=dict)       # chart id -> its SVG, for the page
    notes: list[str] = field(default_factory=list)                 # what went wrong along the way, for the owner
    assessment: dict[str, Any] | None = None                       # what assess recorded
    desk_rounds: int = 0
    thesis: str | None = None
    outline: list[Any] = field(default_factory=list)               # the SectionBriefs, in reading order
    edit_rounds: int = 0
    mail: dict[str, Any] | None = None                             # what prepare_mail set for the asker's mail
    record: "Record | None" = None                                 # the weekly letter: the stored days as SQL
    story: Any = None                                              # the weekly letter: the press's week (news.week_story)
    challenges: list[dict[str, Any]] = field(default_factory=list)  # the weekly letter: what the sceptic said
    earlier_letters: list[dict[str, Any]] = field(default_factory=list)  # the weekly letter: the last findings, newest first
    conversation_id: int | None = None                             # a chat: its conversation
    memory: list[dict[str, Any]] = field(default_factory=list)     # a chat: what the owner asked to keep
    studio: dict[str, Any] = field(default_factory=dict)           # a Studio turn: mode, budget, memory index, summary, cards
    _chart_seq: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def prefix(self) -> str:
        return f"runs/{self.run_id}"

    @property
    def stored_days(self) -> list[date]:
        return [date.fromisoformat(d["run"]["simulation_date"]) for d in self.days]

    def day(self, day: date) -> dict[str, Any] | None:
        return next((d for d in self.days if d["run"]["simulation_date"] == str(day)), None)

    def check_budget(self) -> None:
        """Raise when the run's model spend has passed its cap."""
        if self.cost.model_usd >= self.cost_cap_usd:
            raise BudgetExceeded(f"this run has spent ${self.cost.model_usd:.2f} of its ${self.cost_cap_usd:.2f} cap")

    async def take_searches(self, n: int = 1) -> int:
        """Reserve up to ``n`` paid searches from the run's budget; returns how many were granted."""
        async with self._lock:
            granted = max(0, min(n, self.max_searches - self.searches_used))
            self.searches_used += granted
            return granted

    async def next_chart_id(self) -> str:
        """A fresh chart id, safe when several writers draw at once."""
        async with self._lock:
            self._chart_seq += 1
            return f"c{self._chart_seq}"
