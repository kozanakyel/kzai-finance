"""Every datum a run uses becomes an evidence row: kind, source, url, retrieved_at, payload.

The text cites a row as ``E<id>``; the editor and the output check hold every number to a row.
The log belongs to one run; adding rows is safe from many tool calls at once (each write is its
own short transaction).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select

from app.shared.text import no_nul
from app.infra.db.models import Evidence
from app.infra.db.session import session
from app.shared.clock import utcnow

CITATION = re.compile(r"\[E(\d+)\]")
AGENT_TAIL = 14     # the last points of a series an agent sees; the evidence keeps the whole series


@dataclass(frozen=True)
class Datum:
    """What a source returned, before it is filed. ``kind`` names the source function
    (``flows.etf_flows``), so a chart knows which data it is looking at."""

    source: str
    url: str | None
    data: Any
    kind: str = ""

    def as_json(self) -> dict[str, Any]:
        return {"source": self.source, "url": self.url, "data": self.data, "kind": self.kind}

    @classmethod
    def from_json(cls, value: dict[str, Any]) -> "Datum":
        return cls(source=value["source"], url=value.get("url"), data=value.get("data"), kind=value.get("kind") or "")


def agent_view(data: Any) -> Any:
    """What an agent reads of a datum: a long ``series`` is cut to its last points, with a note."""
    if isinstance(data, dict) and isinstance(data.get("series"), list) and len(data["series"]) > AGENT_TAIL:
        series = data["series"]
        return {**data, "series": series[-AGENT_TAIL:],
                "series_note": f"the last {AGENT_TAIL} of {len(series)} points; the whole series stays in the evidence for charts"}
    return data


@dataclass(frozen=True)
class Filed:
    """A filed evidence row, as tools hand it to an agent."""

    id: int
    kind: str
    source: str
    url: str | None
    retrieved_at: datetime
    data: Any = field(compare=False)

    @property
    def key(self) -> str:
        return f"E{self.id}"

    def for_agent(self) -> dict[str, Any]:
        return {"ok": True, "evidence": self.key, "source": self.source,
                "retrieved_at": self.retrieved_at.strftime("%Y-%m-%d %H:%M UTC"), "data": agent_view(self.data)}

    def cite(self) -> dict[str, Any]:
        """The row as the sources list of a page shows it."""
        return {"id": self.key, "kind": self.kind, "source": self.source, "url": self.url,
                "retrieved_at": self.retrieved_at.strftime("%Y-%m-%d %H:%M UTC")}


def cited_ids(text: str | None) -> list[int]:
    return [int(n) for n in CITATION.findall(text or "")]


def strip_citations(text: str | None) -> str:
    return re.sub(r"\s*\[E\d+\]", "", text or "").strip()


class EvidenceLog:
    def __init__(self, run_id: int) -> None:
        self.run_id = run_id
        self.rows: dict[int, Filed] = {}

    async def add(self, datum: Datum) -> Filed:
        now = utcnow()
        async with session() as db:
            row = Evidence(run_id=self.run_id, kind=datum.kind, source=datum.source, url=datum.url, retrieved_at=now,
                           payload=no_nul(datum.data))
            db.add(row)
            await db.flush()
            filed = Filed(id=row.id, kind=datum.kind, source=datum.source, url=datum.url, retrieved_at=now, data=datum.data)
        self.rows[filed.id] = filed
        return filed

    def has(self, evidence_id: int | str) -> bool:
        return self._id(evidence_id) in self.rows

    def get(self, evidence_id: int | str) -> Filed | None:
        return self.rows.get(self._id(evidence_id))

    @staticmethod
    def _id(evidence_id: int | str) -> int:
        if isinstance(evidence_id, int):
            return evidence_id
        text = str(evidence_id).strip().strip("[]")
        return int(text[1:]) if text[:1] in ("E", "e") and text[1:].isdigit() else -1

    @classmethod
    async def load(cls, run_id: int) -> "EvidenceLog":
        """The log of a stored run, for rendering it again."""
        log = cls(run_id)
        async with session() as db:
            for row in (await db.execute(select(Evidence).where(Evidence.run_id == run_id))).scalars():
                log.rows[row.id] = Filed(id=row.id, kind=row.kind, source=row.source, url=row.url,
                                         retrieved_at=row.retrieved_at, data=row.payload)
        return log
