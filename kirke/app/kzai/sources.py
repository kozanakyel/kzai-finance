"""KZAI's routes as sources: made once per run, and each answer shaped by its view before
anything else sees it (temperaments only, never one person).

Routes about one stored day never change, so they keep for a day; the routes about the whole
record (latest, record, scorecard, people, anchors) keep for half an hour.
"""
from __future__ import annotations

from app.evidence.log import Datum
from app.kzai.client import kzai_get, kzai_proof
from app.kzai.views import proof_view, view_of
from app.sources.cache import DAILY, HOURLY, source

LABELS = {
    "latest": "KZAI, the latest stored day", "record": "KZAI, the crowd's record", "scorecard": "KZAI scorecard",
    "people": "KZAI, the crowd by temperament", "beliefs": "KZAI, belief notes by temperament",
    "anchors": "KZAI anchors (hash chain of the stored days)", "day": "KZAI day", "story": "KZAI day story (ledger patterns)",
    "messages": "KZAI messages", "tool-calls": "KZAI tool calls", "newspaper": "KZAI newspaper",
}


@source(ttl=HOURLY)
async def kzai_route(endpoint: str) -> Datum:
    """One route about the whole record (latest, record, scorecard, people, beliefs, anchors), as its view."""
    url, raw = await kzai_get(endpoint)  # type: ignore[arg-type]
    return Datum(LABELS.get(endpoint, f"KZAI {endpoint}"), url, view_of(endpoint, raw), kind=f"kzai.{endpoint}")


@source(ttl=DAILY)
async def kzai_day_route(endpoint: str, day: str) -> Datum:
    """One route about one stored day (day, story, messages, tool-calls, newspaper), as its view."""
    url, raw = await kzai_get(endpoint, day)  # type: ignore[arg-type]
    return Datum(f"{LABELS.get(endpoint, f'KZAI {endpoint}')}, {day}", url, view_of(endpoint, raw), kind=f"kzai.{endpoint}")


@source(ttl=DAILY)
async def kzai_anchor_proof(day: str) -> Datum:
    """The OpenTimestamps proof of an anchored day: its size and hash, not the bytes."""
    url, content = await kzai_proof(day)
    return Datum(f"KZAI anchor proof, {day}", url, proof_view(day, url, content), kind="kzai.anchor_proof")
