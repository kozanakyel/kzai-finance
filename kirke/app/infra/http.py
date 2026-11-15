"""Plain HTTP for the public data APIs: one shared client, readable errors, no keys in messages."""
from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.shared.errors import ExternalAPIError

USER_AGENT = "Mozilla/5.0 (compatible; Kirke/0.2)"

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(headers={"user-agent": USER_AGENT}, follow_redirects=True, timeout=20.0)
    return _client


async def close() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def _send(method: str, url: str, *, params: dict | None, headers: dict | None, json: Any, timeout_s: float) -> httpx.Response:
    # Origin and path only in errors: query strings can hold API keys.
    parts = urlsplit(url)
    where = f"{parts.scheme}://{parts.netloc}{parts.path}"
    for attempt in (1, 2):
        try:
            response = await client().request(method, url, params=params, headers=headers, json=json, timeout=timeout_s)
            break
        except httpx.TransportError as exc:          # a passing network fault (DNS, reset): one more try
            if attempt == 2:
                raise ExternalAPIError(f"{where} did not answer: {type(exc).__name__}") from exc
            await asyncio.sleep(1.0)
        except httpx.HTTPError as exc:
            raise ExternalAPIError(f"{where} did not answer: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise ExternalAPIError(f"{where} returned HTTP {response.status_code}")
    return response


async def get_json(url: str, *, params: dict | None = None, headers: dict | None = None, timeout_s: float = 20.0) -> Any:
    return (await _send("GET", url, params=params, headers=headers, json=None, timeout_s=timeout_s)).json()


async def get_text(url: str, *, params: dict | None = None, headers: dict | None = None, timeout_s: float = 20.0) -> str:
    return (await _send("GET", url, params=params, headers=headers, json=None, timeout_s=timeout_s)).text


async def post_text(url: str, *, json: Any, headers: dict | None = None, timeout_s: float = 20.0) -> str:
    return (await _send("POST", url, params=None, headers=headers, json=json, timeout_s=timeout_s)).text
