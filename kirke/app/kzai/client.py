"""KZAI's read-only API, the only way Kirke reaches KZAI.

Kirke never imports KZAI code and never connects to its database. The base URL comes from
settings (``https://api.kzai.org`` locally, ``http://kzai-api:8000`` on the server) and every
call carries the bearer key. Every path names the coin; the API picks the live crowd when no
population is given (the scorecard lists every crowd at once).

``kzai_url`` is the fetch address. A citation a reader can open is ``kzai_public_url`` in
``app.kzai.public``: the two must not be mixed, or a Weekly issue leaks the internal host.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Literal

import httpx

from app.config.settings import settings
from app.infra import http
from app.shared.errors import ExternalAPIError, MissingKeyError

Endpoint = Literal["latest", "day", "story", "newspaper", "messages", "record", "people", "beliefs", "tool-calls",
                   "scorecard", "anchors", "anchor-proof"]

_PATHS = {
    "latest": "/crowd/latest/{symbol}",
    "record": "/crowd/record/{symbol}",
    "scorecard": "/crowd/scorecard/{symbol}",
    "people": "/crowd/people/{symbol}",
    "beliefs": "/crowd/beliefs/{symbol}",
    "day": "/crowd/days/{symbol}/{day}",
    "story": "/crowd/story/{symbol}/{day}",
    "messages": "/crowd/messages/{symbol}/{day}",
    "tool-calls": "/crowd/tool-calls/{symbol}/{day}",
    "newspaper": "/newspaper/{symbol}/{day}",
    "anchors": "/anchors/{symbol}",
    "anchor-proof": "/anchors/{symbol}/{day}/proof",
}
NEEDS_DAY = frozenset({"day", "story", "messages", "tool-calls", "newspaper", "anchor-proof"})


def kzai_url(endpoint: Endpoint, day: date | str | None = None, symbol: str | None = None) -> str:
    if endpoint in NEEDS_DAY and not day:
        raise ValueError(f"The {endpoint} endpoint needs a day (YYYY-MM-DD)")
    path = _PATHS[endpoint].format(symbol=(symbol or settings.symbol).upper(), day=str(day) if day else "")
    return f"{settings.kzai_api_base.rstrip('/')}{path}"


def _auth() -> dict[str, str]:
    if not settings.kzai_api_key:
        raise MissingKeyError("KZAI_API_KEY")
    return {"Authorization": f"Bearer {settings.kzai_api_key}"}


async def kzai_get(endpoint: Endpoint, day: date | str | None = None, *, symbol: str | None = None,
                   population: str | None = None) -> tuple[str, Any]:
    """One GET; returns ``(url, json)``. A 404 (no run stored for that day) raises ExternalAPIError."""
    headers = _auth()
    url = kzai_url(endpoint, day, symbol)
    data = await http.get_json(url, params={"population": population} if population else None,
                               headers=headers, timeout_s=40.0)
    return url, data


async def kzai_proof(day: date | str, *, symbol: str | None = None) -> tuple[str, bytes]:
    """The OpenTimestamps proof of an anchored day, as the raw ``.ots`` file."""
    headers = _auth()
    url = kzai_url("anchor-proof", day, symbol)
    try:
        response = await http.client().get(url, headers=headers, timeout=40.0)
    except httpx.HTTPError as exc:
        raise ExternalAPIError(f"{url} did not answer: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise ExternalAPIError(f"{url} returned HTTP {response.status_code}")
    return url, response.content


async def kzai_health() -> dict[str, Any]:
    return await http.get_json(f"{settings.kzai_api_base.rstrip('/')}/health")
