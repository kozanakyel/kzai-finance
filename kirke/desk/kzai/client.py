"""KZAI's read-only API, the only way Kirke reaches KZAI.

Kirke never imports KZAI code and never connects to its database. The base URL comes from
settings (``https://api.kzai.org`` locally, ``http://kzai-api:8000`` on the server) and every
call carries the bearer key. Every path names the coin; the API picks the live crowd when no
population is given.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Literal

from desk.config.settings import settings
from desk.infra import http
from desk.shared.errors import MissingKeyError

Endpoint = Literal["latest", "day", "story", "newspaper", "messages", "record", "people", "beliefs", "tool-calls"]

_PATHS = {
    "latest": "/crowd/latest/{symbol}",
    "record": "/crowd/record/{symbol}",
    "people": "/crowd/people/{symbol}",
    "beliefs": "/crowd/beliefs/{symbol}",
    "day": "/crowd/days/{symbol}/{day}",
    "story": "/crowd/story/{symbol}/{day}",
    "messages": "/crowd/messages/{symbol}/{day}",
    "tool-calls": "/crowd/tool-calls/{symbol}/{day}",
    "newspaper": "/newspaper/{symbol}/{day}",
}
NEEDS_DAY = frozenset({"day", "story", "messages", "tool-calls", "newspaper"})


def kzai_url(endpoint: Endpoint, day: date | str | None = None, symbol: str | None = None) -> str:
    if endpoint in NEEDS_DAY and not day:
        raise ValueError(f"The {endpoint} endpoint needs a day (YYYY-MM-DD)")
    path = _PATHS[endpoint].format(symbol=(symbol or settings.symbol).upper(), day=str(day) if day else "")
    return f"{settings.kzai_api_base.rstrip('/')}{path}"


async def kzai_get(endpoint: Endpoint, day: date | str | None = None, *, symbol: str | None = None,
                   population: str | None = None) -> tuple[str, Any]:
    """One GET; returns ``(url, json)``. A 404 (no run stored for that day) raises ExternalAPIError."""
    if not settings.kzai_api_key:
        raise MissingKeyError("KZAI_API_KEY")
    url = kzai_url(endpoint, day, symbol)
    data = await http.get_json(url, params={"population": population} if population else None,
                               headers={"Authorization": f"Bearer {settings.kzai_api_key}"}, timeout_s=40.0)
    return url, data


async def kzai_health() -> dict[str, Any]:
    return await http.get_json(f"{settings.kzai_api_base.rstrip('/')}/health")
