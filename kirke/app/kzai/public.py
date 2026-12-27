"""Public, human-clickable citations for KZAI's record.

Kirke fetches KZAI over ``KZAI_API_BASE`` (``https://api.kzai.org`` locally,
``http://kzai-api:8000`` on the server). Those addresses are for machines: the
API wants a key, a browser GET of ``mcp.kzai.org/mcp`` is not a page, and the
Docker hostname is not reachable from a reader's browser. Every evidence row
that a Weekly issue or a report may print therefore cites a page on
``KZAI_PUBLIC_SITE`` (``https://kzai.org`` by default).

The mapping lives here so sources, tools and charts stay consistent: coin
``eth`` / ``strk`` is kept, Bitcoin is omitted, and a stored day keeps its
``YYYY-MM-DD`` date. Readers are never sent to ``/mcp``, to an internal
hostname, or to the key-gated API.
"""
from __future__ import annotations

import ipaddress
import re
from datetime import date
from urllib.parse import urlencode, urlsplit

from app.config.settings import settings
from app.kzai.client import Endpoint

# Site coin ids, as kzai.org reads ``?coin=``. Bitcoin is the default and stays out of the address.
_COIN_QUERY = {"BTCUSDT": None, "ETHUSDT": "eth", "STRKUSDT": "strk"}

# Each API route has one public page. Day routes keep ``?date=``; the record and the crowd do not.
_PAGES: dict[Endpoint, str] = {
    "latest": "/today",
    "day": "/today",
    "story": "/today",
    "messages": "/today",
    "tool-calls": "/today",
    "newspaper": "/newspaper",
    "record": "/record",
    "scorecard": "/record",
    "people": "/population",
    "beliefs": "/population",
    "anchors": "/record",
    "anchor-proof": "/today",
}
_NEEDS_DAY = frozenset({"day", "story", "messages", "tool-calls", "newspaper", "anchor-proof"})

# Inverse of ``client._PATHS``, used to rewrite a cached or leftover API address.
_API_PATH = re.compile(
    r"^/(?:crowd/(?P<crowd>latest|record|scorecard|people|beliefs|days|story|messages|tool-calls)"
    r"|newspaper|anchors)"
    r"/(?P<symbol>BTCUSDT|ETHUSDT|STRKUSDT)"
    r"(?:/(?P<day>\d{4}-\d{2}-\d{2}))?"
    r"(?P<proof>/proof)?/?$",
    re.IGNORECASE,
)
_CROWD_ENDPOINT = {
    "latest": "latest", "record": "record", "scorecard": "scorecard", "people": "people",
    "beliefs": "beliefs", "days": "day", "story": "story", "messages": "messages",
    "tool-calls": "tool-calls",
}

_BLOCKED_HOSTS = frozenset({
    "kzai-api", "localhost", "api.kzai.org", "mcp.kzai.org",
})
_BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".lan")
_LEAK = re.compile(
    r"(?:https?://)?(?:kzai-api(?::\d+)?|localhost(?::\d+)?|127\.0\.0\.1(?::\d+)?|"
    r"\[::1\](?::\d+)?|api\.kzai\.org|mcp\.kzai\.org|"
    r"(?:10|127)\.\d{1,3}\.\d{1,3}\.\d{1,3}(?::\d+)?|"
    r"192\.168\.\d{1,3}\.\d{1,3}(?::\d+)?|"
    r"172\.(?:1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}(?::\d+)?)",
    re.IGNORECASE,
)


def public_site() -> str:
    """The public KZAI site, without a trailing slash."""
    return (settings.kzai_public_site or "https://kzai.org").rstrip("/")


def _symbol(symbol: str | None) -> str:
    return (symbol or settings.symbol).upper()


def _coin_query(symbol: str | None) -> str | None:
    key = _symbol(symbol)
    if key not in _COIN_QUERY:
        raise ValueError(f"unknown KZAI symbol {symbol!r}; use BTCUSDT, ETHUSDT or STRKUSDT")
    return _COIN_QUERY[key]


def kzai_public_url(endpoint: Endpoint, day: date | str | None = None, symbol: str | None = None) -> str:
    """The kzai.org page a reader should open for this API route, coin and day."""
    if endpoint not in _PAGES:
        raise ValueError(f"unknown KZAI endpoint {endpoint!r}")
    path = _PAGES[endpoint]
    if endpoint in _NEEDS_DAY and not day:
        raise ValueError(f"The {endpoint} endpoint needs a day (YYYY-MM-DD)")
    query: list[tuple[str, str]] = []
    if endpoint in _NEEDS_DAY:
        query.append(("date", str(day)[:10]))
    coin = _coin_query(symbol)
    if coin:
        query.append(("coin", coin))
    url = f"{public_site()}{path}"
    if query:
        url = f"{url}?{urlencode(query)}"
    if endpoint == "anchors":
        url = f"{url}#sealed"
    return url


def rewrite_api_url(url: str | None) -> str | None:
    """If ``url`` is a KZAI API address, the matching public page; otherwise ``url`` unchanged."""
    if not url:
        return url
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if not _looks_like_kzai_api(host, parts.path):
        return url
    match = _API_PATH.match(parts.path)
    if not match:
        return url
    endpoint = _endpoint_of(parts.path, match)
    day = match.group("day")
    symbol = match.group("symbol").upper()
    try:
        return kzai_public_url(endpoint, day, symbol)
    except ValueError:
        return url


def public_citation(url: str | None) -> str | None:
    """A citation URL safe to store: KZAI API addresses become public pages, others stay."""
    return rewrite_api_url(url)


def _looks_like_kzai_api(host: str, path: str) -> bool:
    if not (path.startswith("/crowd/") or path.startswith("/newspaper/") or path.startswith("/anchors/")):
        return False  # pragma: allowlist secret
    api_host = (urlsplit(settings.kzai_api_base).hostname or "").lower()
    return host in {"kzai-api", "api.kzai.org", "localhost", "127.0.0.1", api_host} or host.endswith(".kzai-api")


def _endpoint_of(path: str, match: re.Match[str]) -> Endpoint:
    if path.lower().startswith("/newspaper/"):
        return "newspaper"
    if path.lower().startswith("/anchors/"):
        return "anchor-proof" if match.group("proof") else "anchors"
    crowd = (match.group("crowd") or "").lower()
    return _CROWD_ENDPOINT[crowd]  # type: ignore[return-value]


def _is_private_host(host: str) -> bool:
    if not host:
        return True  # pragma: allowlist secret
    if host in _BLOCKED_HOSTS or host.endswith(_BLOCKED_SUFFIXES):
        return True  # pragma: allowlist secret
    if "." not in host and ":" not in host:
        return True  # pragma: allowlist secret  # Docker service names and other single-label hosts
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False  # pragma: allowlist secret
    return not ip.is_global


def citation_block_reason(url: str | None) -> str | None:
    """Why a reader cannot open this address, or ``None`` when it is absent or public.

    Market API hosts that start with ``api.`` stay a separate, older rule of the page
    (shown, not linked). This check is the leak guard: internal Docker names, loopback,
    RFC1918 addresses, the key-gated KZAI API, and the MCP endpoint.
    """
    if not url:
        return None
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return f"{url} is not an http(s) address a reader can open"
    if host in {"api.kzai.org", "mcp.kzai.org"} or host.endswith(".mcp.kzai.org"):
        return f"{url} is not a public human citation"
    if _is_private_host(host):
        return f"{url} points at an internal or private host"
    if parts.scheme == "http" and _is_private_host(host):
        return f"{url} is a non-public http address"
    return None


def is_public_citation(url: str | None) -> bool:
    return citation_block_reason(url) is None


def leaked_addresses(text: str | None) -> list[str]:
    """Internal, private or non-public addresses found in HTML, PDF text or a URL list."""
    if not text:
        return []
    found = [m.group(0) for m in _LEAK.finditer(text)]
    return list(dict.fromkeys(found))


def assert_public_text(text: str, *, where: str) -> None:
    leaks = leaked_addresses(text)
    if leaks:
        raise ValueError(f"{where} still carries a non-public address: {', '.join(leaks)}")

