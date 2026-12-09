"""Plain HTTP for the public data APIs: one shared client, readable errors, no keys in messages.

Every GET to an outside site goes through Bright Data's Web Unlocker, locally and on the server,
so no source's per-IP limit (bitcoin-data.com allows 15 calls a day per IP) or block ever lands on
Kirke's own address. When the Unlocker cannot fetch a page, the request is made directly once.

Requests that carry a key stay direct, so no key passes through a third party: a request with an
Authorization or key header, and the hosts in ``DIRECT_HOSTS`` (keys in their query string, or
Kirke's own services).
"""
from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.shared.errors import ExternalAPIError

USER_AGENT = "Mozilla/5.0 (compatible; Kirke/0.2)"
UNLOCKER = "https://api.brightdata.com/request"
UNLOCKER_USD = 0.0015            # Bright Data's Web Unlocker, per successful request
DIRECT_HOSTS = {
    "api.etherscan.io", "api.stlouisfed.org", "api.coingecko.com",       # the key is in the query or a header
    "api.kzai.org", "kzai-api", "treg.to", "api.brightdata.com",          # Kirke's and its providers' own services
    "kirkeai.org", "www.kirkeai.org", "api.kirkeai.org", "api.resend.com",
}
KEY_HEADERS = {"authorization", "x-api-key", "x-cg-demo-api-key", "x-cg-pro-api-key", "apikey"}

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


def through_unlocker(method: str, url: str, headers: dict | None) -> bool:
    """Whether this request goes through the Web Unlocker."""
    from app.config.settings import settings

    if method != "GET" or not settings.fetch_via_unlocker:
        return False
    if not (settings.web_unlocker_brightdata_api_key and settings.brightdata_zone):
        return False
    host = (urlsplit(url).hostname or "").lower()
    if host in DIRECT_HOSTS or host.endswith(".kirkeai.org") or host in ("localhost", "127.0.0.1"):
        return False
    return not any(name.lower() in KEY_HEADERS for name in (headers or {}))


def _charge(usd: float) -> None:
    """Book a paid fetch on the run that made it, when there is one."""
    try:
        from app.runtime.state import current_run

        run = current_run.get()
        if run is not None:
            run.cost.add_data("brightdata", usd)
    except Exception:  # noqa: BLE001 - billing must never break a fetch
        pass


async def _unlocked(url: str, params: dict | None, timeout_s: float) -> httpx.Response | None:
    """The page through the Web Unlocker, or ``None`` when it could not fetch it."""
    from app.config.settings import settings

    target = str(httpx.URL(url, params=params)) if params else url
    body = {"zone": settings.brightdata_zone, "url": target, "format": "raw", "method": "GET"}
    if settings.brightdata_country:
        body["country"] = settings.brightdata_country
    try:
        response = await client().post(UNLOCKER, json=body, timeout=max(timeout_s, 60.0),
                                       headers={"Authorization": f"Bearer {settings.web_unlocker_brightdata_api_key}"})
    except httpx.HTTPError:
        return None
    if response.status_code >= 400 or response.headers.get("x-brd-error") or response.headers.get("x-luminati-error"):
        return None
    _charge(UNLOCKER_USD)
    return response


async def _send(method: str, url: str, *, params: dict | None, headers: dict | None, json: Any, timeout_s: float) -> httpx.Response:
    # Origin and path only in errors: query strings can hold API keys.
    parts = urlsplit(url)
    where = f"{parts.scheme}://{parts.netloc}{parts.path}"
    if through_unlocker(method, url, headers):
        unlocked = await _unlocked(url, params, timeout_s)
        if unlocked is not None:
            return unlocked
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
