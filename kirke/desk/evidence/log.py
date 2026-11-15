"""Every datum that enters a report becomes an evidence row: source, url, retrieved_at, payload.

A draft cites a row as ``E<id>``. The log belongs to one report; adding a row is safe from
many tool calls running at once (each write is its own short transaction).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select

from desk.infra.db.models import Evidence
from desk.infra.db.session import session
from desk.shared.clock import utcnow

CITATION = re.compile(r"\[E(\d+)\]")


@dataclass(frozen=True)
class Datum:
    """What a source returned, before it is filed."""

    source: str
    url: str | None
    data: Any


@dataclass(frozen=True)
class Filed:
    """A filed evidence row, as tools hand it to an agent."""

    id: int
    source: str
    url: str | None
    retrieved_at: datetime
    data: Any

    @property
    def key(self) -> str:
        return f"E{self.id}"

    def for_agent(self) -> dict[str, Any]:
        return {"ok": True, "evidence": self.key, "source": self.source,
                "retrieved_at": self.retrieved_at.strftime("%Y-%m-%d %H:%M UTC"), "data": self.data}


def cited_ids(text: str | None) -> list[int]:
    return [int(n) for n in CITATION.findall(text or "")]


def strip_citations(text: str | None) -> str:
    return re.sub(r"\s*\[E\d+\]", "", text or "").strip()


class EvidenceLog:
    def __init__(self, report_id: int) -> None:
        self.report_id = report_id
        self.rows: dict[int, Filed] = {}

    async def add(self, datum: Datum) -> Filed:
        now = utcnow()
        async with session() as db:
            row = Evidence(report_id=self.report_id, source=datum.source, url=datum.url, retrieved_at=now,
                           payload=datum.data)
            db.add(row)
            await db.flush()
            filed = Filed(id=row.id, source=datum.source, url=datum.url, retrieved_at=now, data=datum.data)
        self.rows[filed.id] = filed
        return filed

    def has(self, evidence_id: int) -> bool:
        return evidence_id in self.rows

    def get(self, evidence_id: int) -> Filed | None:
        return self.rows.get(evidence_id)

    @classmethod
    async def load(cls, report_id: int) -> "EvidenceLog":
        """The log of a stored report, for rendering it again."""
        log = cls(report_id)
        async with session() as db:
            for row in (await db.execute(select(Evidence).where(Evidence.report_id == report_id))).scalars():
                log.rows[row.id] = Filed(id=row.id, source=row.source, url=row.url, retrieved_at=row.retrieved_at,
                                         data=row.payload)
        return log
