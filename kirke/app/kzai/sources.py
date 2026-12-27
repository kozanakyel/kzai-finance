"""KZAI's routes as sources: made once per run, and each answer shaped by its view before
anything else sees it (temperaments only, never one person).

Routes about one stored day never change, so they keep for a day; the routes about the whole
record (latest, record, scorecard, people, anchors) keep for half an hour.
"""
from __future__ import annotations

from app.evidence.log import Datum
from app.kzai.client import kzai_get, kzai_proof
from app.kzai.public import kzai_public_url
from app.kzai.views import proof_view, view_of
from app.sources.cache import DAILY, HOURLY, source

LABELS = {
    "latest": "KZAI, the latest stored day", "record": "KZAI, the crowd's record", "scorecard": "KZAI scorecard",
    "people": "KZAI, the crowd by temperament", "beliefs": "KZAI, belief notes by temperament",
    "anchors": "KZAI anchors (hash chain of the stored days)", "day": "KZAI day", "story": "KZAI day story (ledger patterns)",
    "messages": "KZAI messages", "tool-calls": "KZAI tool calls", "newspaper": "KZAI newspaper",
}


@source(ttl=HOURLY)
async def kzai_route(endpoint: str, symbol: str | None = None) -> Datum:
    """One route about the whole record (latest, record, scorecard, people, beliefs, anchors), as its view.
    ``symbol`` picks an altcoin arena (ETHUSDT, STRKUSDT); left out, Bitcoin."""
    _, raw = await kzai_get(endpoint, symbol=symbol)  # type: ignore[arg-type]
    label = LABELS.get(endpoint, f"KZAI {endpoint}") + (f" ({symbol})" if symbol else "")
    return Datum(label, kzai_public_url(endpoint, symbol=symbol), view_of(endpoint, raw),  # type: ignore[arg-type]
                 kind=f"kzai.{endpoint}")


@source(ttl=DAILY)
async def kzai_day_route(endpoint: str, day: str, symbol: str | None = None) -> Datum:
    """One route about one stored day (day, story, messages, tool-calls, newspaper), as its view.
    ``symbol`` picks an altcoin arena (ETHUSDT, STRKUSDT); left out, Bitcoin."""
    _, raw = await kzai_get(endpoint, day, symbol=symbol)  # type: ignore[arg-type]
    label = f"{LABELS.get(endpoint, f'KZAI {endpoint}')}{f' ({symbol})' if symbol else ''}, {day}"
    return Datum(label, kzai_public_url(endpoint, day, symbol), view_of(endpoint, raw),  # type: ignore[arg-type]
                 kind=f"kzai.{endpoint}")


@source(ttl=DAILY)
async def kzai_anchor_proof(day: str) -> Datum:
    """The OpenTimestamps proof of an anchored day: its size and hash, not the bytes."""
    _, content = await kzai_proof(day)
    cite = kzai_public_url("anchor-proof", day)
    return Datum(f"KZAI anchor proof, {day}", cite, proof_view(day, cite, content), kind="kzai.anchor_proof")
