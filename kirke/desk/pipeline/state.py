"""The working state of one report run. The shell creates it, the agents' tools fill it,
the renderer reads it."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from desk.charts.theme import ChartImage
from desk.config.settings import settings
from desk.evidence.log import Datum, EvidenceLog, Filed
from desk.infra.llm.models import RunCost
from desk.report.draft import Classification, ReportPlan


@dataclass
class ReportRun:
    report_id: int
    question: str
    lang: str
    classification: Classification
    today: date
    log: EvidenceLog
    days: list[dict[str, Any]]                     # kzai_days payloads, oldest first
    cost: RunCost = field(default_factory=RunCost)
    plan: ReportPlan | None = None
    pack: dict[str, Filed] = field(default_factory=dict)        # what collect filed, by name
    charts: dict[str, tuple[ChartImage, Filed]] = field(default_factory=dict)
    gaps: dict[str, str] = field(default_factory=dict)          # sources that failed, and why
    searches_used: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def stored_days(self) -> list[date]:
        return [date.fromisoformat(d["run"]["simulation_date"]) for d in self.days]

    def day(self, day: date) -> dict[str, Any] | None:
        return next((d for d in self.days if d["run"]["simulation_date"] == str(day)), None)

    async def take_searches(self, n: int = 1) -> int:
        """Reserve up to ``n`` searches from the run's budget; returns how many were granted."""
        async with self._lock:
            granted = max(0, min(n, settings.max_searches - self.searches_used))
            self.searches_used += granted
            return granted

    async def file(self, name: str, datum: Datum) -> Filed:
        filed = await self.log.add(datum)
        self.pack[name] = filed
        return filed
