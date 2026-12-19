"""Treg gateway client (treg.to): one token for many search, news, X and fetch providers.

Copied from KZAI (app/infra/services/treg_service.py); Kirke adds only ``routed``, the
gateway-routed call the old TypeScript tools used.

Treg proxies each provider's real API: ``{METHOD} https://treg.to/call/<endpoint-id>``
with header ``X-Treg-Token``. The body and query pass through unchanged, and the answer
is the provider's own. Treg picks the credential per call. A key the team registered as
a connection (our Tavily, Perplexity, BrightData) always wins and is never metered.
Otherwise Treg's own key is used and the call bills the prepaid balance. The exact charge
comes back in ``X-Treg-Cost-Micro`` (micro-USD).

Treg never switches provider on a direct endpoint id, and never falls back from our key
to its own. The fallback order is therefore the caller's job: ``call()`` never raises,
it returns a ``TregCall`` whose ``ok`` says whether to try the next rung.

Live calls send ``Cache-Control: no-cache``, because a cache hit in Treg's archive may
answer with a stored result instead of a live search.

Provider formats stay here. ``news_search`` and ``x_search`` turn each provider's answer
into ``TregItem`` rows with an absolute UTC ``published_at`` (``None`` when the provider
gave no usable date). TinyFish dates like "5 hours ago" are resolved against the call time.

Limits and fallback. Each provider's published rate limit is enforced here, before the
call leaves the process (``PROVIDER_LIMITS``; TinyFish search is 30 a minute and 500 an
hour). A call that would wait longer than ``max_wait_s`` for a slot is not sent: it comes
back as status 429 ``local_rate_limit``, so the caller moves to its next rung at once. A
provider 429 is retried once after a short wait. ``first_usable`` runs rungs in order and
returns the first answer with enough results dated in the window, plus every attempt.
Which rungs, in which order, per newspaper section, is the caller's decision (``ai/``).

Prices and limits above were measured on 2026-10-18.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from collections import deque
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Awaitable, Callable, Literal, Optional

import httpx
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.infra.tracing import get_current_run_tree, traceable
from app.shared.logger import get_logger

logger = get_logger(__name__)

TREG_BASE_URL = settings.treg_base_url

NewsProvider = Literal["tinyfish", "keenable", "exa", "tavily", "perplexity"]
XProvider = Literal["anyapi", "tikhub"]

NEWS_ENDPOINTS: dict[str, str] = {
    "tinyfish": "tinyfish.web.search.news",   # free; fetch={} attaches the article text
    "keenable": "keenable.web.search",         # $0.004; snippets up to 10,000 chars
    "exa": "exa.web.search",                   # $0.007 for 10 results; highlights are free
    "tavily": "tavily.web.search",             # our own Tavily key through Treg
    "perplexity": "perplexity.web.search",     # our own Perplexity key; ranked web pages, no date filter
}
X_ENDPOINTS: dict[str, str] = {
    "anyapi": "anyapi.x.search.posts",                        # $0.00075 per page
    "tikhub": "tikhub.x.twitter-web-fetch-search-timeline",   # $0.001 per page
}

# Published per-key rate limits, as (calls, seconds). One bucket per provider product:
# TinyFish search and news search share one key-wide search limit (tinyfish.ai/pricing,
# checked 2026-10-18). Fetch is 150 URLs a minute and 1,000 a day; a search with
# ``fetch={}`` probably draws on that too, which a single process cannot track per day.
PROVIDER_LIMITS: dict[str, list[tuple[int, float]]] = {
    "tinyfish.search": [(30, 60.0), (500, 3600.0)],
    "tinyfish.fetch": [(150, 60.0)],
}
ENDPOINT_BUCKETS: dict[str, str] = {
    "tinyfish.web.search": "tinyfish.search",
    "tinyfish.web.search.news": "tinyfish.search",
    "tinyfish.web.search.publications": "tinyfish.search",
    "tinyfish.web.fetch": "tinyfish.fetch",
}
LOCAL_RATE_LIMIT = "local_rate_limit"
RETRY_429_MAX_WAIT_S = 5.0


class SlidingLimiter:
    """Sliding-window limiter over several (calls, seconds) windows, for one process."""

    def __init__(self, windows: list[tuple[int, float]], clock: Callable[[], float] = time.monotonic) -> None:
        self.windows = windows
        self.clock = clock
        self.stamps: deque[float] = deque()
        self.lock = asyncio.Lock()
        self.horizon = max(seconds for _, seconds in windows)

    def wait_needed(self, now: float) -> float:
        """Seconds until one more call fits every window (0 when it fits now)."""
        while self.stamps and now - self.stamps[0] >= self.horizon:
            self.stamps.popleft()
        wait = 0.0
        for calls, seconds in self.windows:
            recent = [t for t in self.stamps if now - t < seconds]
            if len(recent) >= calls:
                wait = max(wait, seconds - (now - recent[-calls]))
        return wait

    async def acquire(self, max_wait_s: float) -> bool:
        """Take a slot, waiting up to ``max_wait_s``; False when no slot comes in time."""
        deadline = self.clock() + max_wait_s
        while True:
            async with self.lock:
                now = self.clock()
                wait = self.wait_needed(now)
                if wait <= 0:
                    self.stamps.append(now)
                    return True
            if now + wait > deadline:
                return False
            await asyncio.sleep(wait)


_LIMITERS: dict[str, SlidingLimiter] = {}


def limiter_for(endpoint_id: str) -> Optional[SlidingLimiter]:
    """The shared limiter for an endpoint's provider bucket, or None when it has no limit."""
    bucket = ENDPOINT_BUCKETS.get(endpoint_id)
    if bucket is None:
        return None
    if bucket not in _LIMITERS:
        _LIMITERS[bucket] = SlidingLimiter(PROVIDER_LIMITS[bucket])
    return _LIMITERS[bucket]


class TregCall(BaseModel):
    """One call through Treg. ``status_code`` 0 means the request never got an answer."""

    endpoint_id: str
    status_code: int
    data: Any = None
    error: Optional[str] = None
    cost_micro: int = 0
    served_by: Optional[str] = None
    call_id: Optional[str] = None
    latency_s: float = 0.0

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300 and self.error is None

    @property
    def cost_usd(self) -> float:
        return self.cost_micro / 1_000_000


class TregItem(BaseModel):
    """One search result or post, in one shape whatever the provider."""

    provider: str
    title: str = ""
    url: str = ""
    published_at: Optional[datetime] = None
    snippet: str = ""
    text: Optional[str] = None            # full page text, when the provider attached it
    author: Optional[str] = None
    metrics: dict[str, int] = Field(default_factory=dict)   # likes, reposts, followers ...

    def published_in(self, start: date, end: date) -> bool:
        """True when published on a UTC day from ``start`` to ``end`` inclusive."""
        return self.published_at is not None and start <= self.published_at.date() <= end


class TregSearch(BaseModel):
    """A search call and its normalised items."""

    call: TregCall
    items: list[TregItem] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.call.ok

    def in_window(self, start: date, end: date) -> list[TregItem]:
        return [item for item in self.items if item.published_in(start, end)]


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------

_RELATIVE = re.compile(r"^(an?|\d+)\s+(second|minute|hour|day|week|month)s?\s+ago$", re.I)
_UNIT_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 7 * 86400, "month": 30 * 86400}


def parse_published(value: Any, now: Optional[datetime] = None) -> Optional[datetime]:
    """Any provider date to an aware UTC datetime, or ``None`` when it cannot be read.

    Accepts ISO 8601 (``Z``, offsets, fractions), RFC 2822 (``Sun, 18 Oct 2026 00:00:00
    GMT``), a bare ``YYYY-MM-DD``, epoch seconds, and relative English (``5 hours ago``,
    ``1 day ago``, ``yesterday``) resolved against ``now``.
    """
    if value is None or value == "":
        return None
    now = now or datetime.now(timezone.utc)
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if text.isdigit() and len(text) >= 9:
        return parse_published(int(text), now)
    low = text.lower()
    if low in ("just now", "now"):
        return now
    if low == "yesterday":
        return now - timedelta(days=1)
    match = _RELATIVE.match(low)
    if match:
        count = 1 if match.group(1) in ("a", "an") else int(match.group(1))
        return now - timedelta(seconds=count * _UNIT_SECONDS[match.group(2)])
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            try:  # X's own format: "Sat Oct 17 18:24:37 +0000 2026"
                parsed = datetime.strptime(text, "%a %b %d %H:%M:%S %z %Y")
            except ValueError:
                return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


# ---------------------------------------------------------------------------
# Normalisers (pure; one per provider answer)
# ---------------------------------------------------------------------------


def _results(data: Any) -> list[dict]:
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        return [r for r in data["results"] if isinstance(r, dict)]
    return []


def normalize_tinyfish(data: Any, now: datetime) -> list[TregItem]:
    items = []
    for r in _results(data):
        fetched = r.get("fetch") if isinstance(r.get("fetch"), dict) else {}
        published = parse_published(fetched.get("published_date"), now) or parse_published(r.get("date"), now)
        items.append(TregItem(
            provider="tinyfish", title=str(r.get("title") or ""), url=str(r.get("url") or ""),
            published_at=published, snippet=str(r.get("snippet") or ""),
            text=fetched.get("text") or None, author=fetched.get("author") or r.get("publisher"),
        ))
    return items


def normalize_keenable(data: Any, now: datetime) -> list[TregItem]:
    return [
        TregItem(
            provider="keenable", title=str(r.get("title") or ""), url=str(r.get("url") or ""),
            published_at=parse_published(r.get("published_at"), now),
            snippet=str(r.get("snippet") or r.get("description") or ""),
        )
        for r in _results(data)
    ]


def normalize_exa(data: Any, now: datetime) -> list[TregItem]:
    items = []
    for r in _results(data):
        highlights = r.get("highlights") if isinstance(r.get("highlights"), list) else []
        items.append(TregItem(
            provider="exa", title=str(r.get("title") or ""), url=str(r.get("url") or ""),
            published_at=parse_published(r.get("publishedDate"), now),
            snippet=" ... ".join(str(h) for h in highlights) or str(r.get("summary") or ""),
            text=r.get("text") or None, author=r.get("author") or None,
        ))
    return items


def normalize_tavily(data: Any, now: datetime) -> list[TregItem]:
    return [
        TregItem(
            provider="tavily", title=str(r.get("title") or ""), url=str(r.get("url") or ""),
            published_at=parse_published(r.get("published_date"), now),
            snippet=str(r.get("content") or ""), text=r.get("raw_content") or None,
        )
        for r in _results(data)
    ]


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def normalize_anyapi_x(data: Any, now: datetime) -> list[TregItem]:
    out = data.get("output") if isinstance(data, dict) else None
    inner = out.get("data") if isinstance(out, dict) else None
    rows = inner.get("items") if isinstance(inner, dict) else None
    items = []
    for t in rows if isinstance(rows, list) else []:
        if not isinstance(t, dict):
            continue
        items.append(TregItem(
            provider="anyapi", url=str(t.get("url") or ""), published_at=parse_published(t.get("createdUtc"), now),
            snippet=str(t.get("text") or ""), author=t.get("authorUsername"),
            metrics={
                "likes": _int(t.get("likeCount")), "reposts": _int(t.get("retweetCount")),
                "replies": _int(t.get("replyCount")), "views": _int(t.get("viewCount")),
                "followers": _int(t.get("authorFollowers")), "verified": int(bool(t.get("authorVerified"))),
            },
        ))
    return items


def normalize_tikhub_x(data: Any, now: datetime) -> list[TregItem]:
    """TikHub: ``data.timeline`` is a flat list; tweets have ``type == "tweet"``."""
    inner = data.get("data") if isinstance(data, dict) else None
    rows = inner.get("timeline") if isinstance(inner, dict) else None
    items = []
    for t in rows if isinstance(rows, list) else []:
        if not isinstance(t, dict) or t.get("type") != "tweet":
            continue
        handle, tweet_id = t.get("screen_name"), t.get("tweet_id")
        user = t.get("user_info") if isinstance(t.get("user_info"), dict) else {}
        items.append(TregItem(
            provider="tikhub", url=f"https://x.com/{handle}/status/{tweet_id}" if handle and tweet_id else "",
            published_at=parse_published(t.get("created_at"), now), snippet=str(t.get("text") or ""),
            author=handle,
            metrics={
                "likes": _int(t.get("favorites")), "reposts": _int(t.get("retweets")),
                "replies": _int(t.get("replies")), "views": _int(t.get("views")),
                "followers": _int(user.get("followers_count")),
            },
        ))
    return items


def normalize_perplexity(data: Any, now: datetime) -> list[TregItem]:
    """Perplexity search: ``date`` is the page's publication date when it has one.
    ``last_updated`` is not used: an update is not a publication."""
    return [
        TregItem(
            provider="perplexity", title=str(r.get("title") or ""), url=str(r.get("url") or ""),
            published_at=parse_published(r.get("date"), now), snippet=str(r.get("snippet") or ""),
        )
        for r in _results(data)
    ]


_NORMALIZERS = {
    "tinyfish": normalize_tinyfish, "keenable": normalize_keenable, "exa": normalize_exa,
    "tavily": normalize_tavily, "perplexity": normalize_perplexity,
    "anyapi": normalize_anyapi_x, "tikhub": normalize_tikhub_x,
}


# ---------------------------------------------------------------------------
# Request builders (pure)
# ---------------------------------------------------------------------------


def news_request(
    provider: NewsProvider, query: str, start: date, end: date, max_results: int = 10, full_text: bool = True,
) -> tuple[str, str, Optional[dict], Optional[dict]]:
    """``(method, endpoint_id, query_params, body)`` for a news search over ``start..end``.

    The provider window is one day wider on each side, because the providers disagree on
    whether their bounds are inclusive. Use ``TregSearch.in_window`` for the exact days.
    """
    lo, hi = (start - timedelta(days=1)).isoformat(), (end + timedelta(days=1)).isoformat()
    endpoint = NEWS_ENDPOINTS[provider]
    if provider == "tinyfish":
        params: dict[str, Any] = {"query": query, "domain_type": "news", "language": "en",
                                  "after_date": lo, "before_date": hi}
        if full_text:
            params["fetch"] = "{}"
        return "GET", endpoint, params, None
    if provider == "keenable":
        return "POST", endpoint, None, {
            "query": query, "mode": "realtime", "published_after": lo, "published_before": hi,
            "max_results": max_results, "snippet_max_length": 10000,
        }
    if provider == "exa":
        body: dict[str, Any] = {
            "query": query, "numResults": min(max_results, 10), "category": "news",
            "startPublishedDate": f"{lo}T00:00:00Z", "endPublishedDate": f"{hi}T00:00:00Z",
        }
        if full_text:
            body["contents"] = {"text": True, "highlights": True}
        return "POST", endpoint, None, body
    if provider == "tavily":
        body = {"query": query, "topic": "news", "search_depth": "advanced", "max_results": max_results,
                "start_date": lo, "end_date": hi, "include_usage": True}
        if full_text:
            body["include_raw_content"] = "markdown"
        return "POST", endpoint, None, body
    if provider == "perplexity":
        # Treg's catalog row allows only query, search_type, max_results, country and the
        # domain/language filters: no date filter. The caller's window filter does that work.
        return "POST", endpoint, None, {"query": query, "search_type": "web", "max_results": min(max_results, 20)}
    raise ValueError(f"unknown news provider {provider!r}")


def x_request(
    provider: XProvider, query: str, since: date, until: date, limit: int = 20, ranking: str = "Latest",
) -> tuple[str, str, Optional[dict], Optional[dict]]:
    """``(method, endpoint_id, query_params, body)`` for an X search from ``since`` 00:00 UTC
    up to ``until`` 00:00 UTC (exclusive). Uses X's ``since_time:``/``until_time:`` epoch
    operators: AnyAPI ignored the date-only ``until:`` in the 2026-10-18 probe."""
    lo = int(datetime(since.year, since.month, since.day, tzinfo=timezone.utc).timestamp())
    hi = int(datetime(until.year, until.month, until.day, tzinfo=timezone.utc).timestamp())
    full_query = f"{query} since_time:{lo} until_time:{hi}"
    if provider == "anyapi":
        return "POST", X_ENDPOINTS[provider], None, {"query": full_query, "queryType": ranking, "limit": limit}
    if provider == "tikhub":
        return "GET", X_ENDPOINTS[provider], {"keyword": full_query, "search_type": ranking}, None
    raise ValueError(f"unknown X provider {provider!r}")


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class TregService:
    """Async Treg client. ``call()`` never raises; the result says whether it worked."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = TREG_BASE_URL,
        timeout_s: float = 90.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.treg_api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.transport = transport   # tests inject httpx.MockTransport

    def _client(self, timeout_s: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout_s, transport=self.transport)

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    @traceable(run_type="tool", name="treg_call", tags=["treg"])
    async def call(
        self,
        endpoint_id: str,
        *,
        method: str = "POST",
        params: Optional[dict] = None,
        body: Optional[dict] = None,
        max_cost_usd: Optional[float] = None,
        live: bool = True,
        max_wait_s: float = 20.0,
        headers: Optional[dict] = None,
    ) -> TregCall:
        """Call one catalog endpoint id, or ``<tool>/<path>`` for a registered connection.

        Waits up to ``max_wait_s`` for the provider's rate-limit slot; past that the call is
        not sent and returns 429 ``local_rate_limit``. A provider 429 is retried once.
        """
        if not self.configured:
            return TregCall(endpoint_id=endpoint_id, status_code=0, error="TREG_API_KEY is not set")
        limiter = limiter_for(endpoint_id)
        if limiter is not None and not await limiter.acquire(max_wait_s):
            logger.warning({"message": "treg_local_rate_limit", "endpoint": endpoint_id})
            return TregCall(endpoint_id=endpoint_id, status_code=429, error=LOCAL_RATE_LIMIT)
        headers = {**(headers or {}), "X-Treg-Token": self.api_key}
        if live:
            headers["Cache-Control"] = "no-cache"
        if max_cost_usd is not None:
            headers["X-Treg-Route-Max-Cost"] = f"{max_cost_usd:.6f}"
        result = await self._send(endpoint_id, method, headers, params, body)
        if result.status_code == 429:
            await asyncio.sleep(min(self._retry_after(result), RETRY_429_MAX_WAIT_S))
            result = await self._send(endpoint_id, method, headers, params, body)
        _report_cost(result)
        if not result.ok:
            logger.warning({"message": "treg_call_not_ok", "endpoint": endpoint_id,
                            "status": result.status_code, "error": (result.error or "")[:200]})
        return result

    @staticmethod
    def _retry_after(result: TregCall) -> float:
        detail = result.data.get("detail") if isinstance(result.data, dict) else None
        value = detail.get("retry_after_s") if isinstance(detail, dict) else None
        try:
            return float(value) if value is not None else 2.0
        except (TypeError, ValueError):
            return 2.0

    async def _send(self, endpoint_id: str, method: str, headers: dict, params: Optional[dict],
                    body: Optional[dict]) -> TregCall:
        started = time.monotonic()
        try:
            async with self._client(self.timeout_s) as client:
                resp = await client.request(
                    method, f"{self.base_url}/call/{endpoint_id}", headers=headers, params=params, json=body,
                )
        except Exception as exc:  # noqa: BLE001 - the caller decides what a failure means
            logger.warning({"message": "treg_call_failed", "endpoint": endpoint_id, "error": str(exc)})
            return TregCall(endpoint_id=endpoint_id, status_code=0, error=f"{type(exc).__name__}: {exc}",
                            latency_s=time.monotonic() - started)
        try:
            data: Any = resp.json()
        except ValueError:
            data = resp.text
        result = TregCall(
            endpoint_id=endpoint_id,
            status_code=resp.status_code,
            data=data,
            error=None if resp.is_success else _error_text(data),
            cost_micro=_int(resp.headers.get("x-treg-cost-micro")),
            served_by=resp.headers.get("x-treg-served-by"),
            call_id=resp.headers.get("x-treg-call-id"),
            latency_s=time.monotonic() - started,
        )
        return result

    async def routed(self, endpoint_id: str, body: dict, max_cost_usd: float = 0.05) -> TregCall:
        """A routed endpoint (``treg.web.search``, ``treg.web.search.news``, ``treg.web.extract``):
        Treg picks the provider. A routed call may try several paid providers, so each one is
        capped well below Treg's $1 default. The answer sits under ``output``."""
        return await self.call(endpoint_id, method="POST", body=body, max_cost_usd=max_cost_usd)

    async def news_search(
        self, provider: NewsProvider, query: str, start: date, end: date,
        max_results: int = 10, full_text: bool = True,
    ) -> TregSearch:
        """News published from ``start`` to ``end`` (UTC days), normalised to ``TregItem``."""
        method, endpoint, params, body = news_request(provider, query, start, end, max_results, full_text)
        call = await self.call(endpoint, method=method, params=params, body=body)
        items = _NORMALIZERS[provider](call.data, datetime.now(timezone.utc)) if call.ok else []
        return TregSearch(call=call, items=items)

    async def x_search(
        self, query: str, since: date, until: date, provider: XProvider = "anyapi",
        limit: int = 20, ranking: str = "Latest",
    ) -> TregSearch:
        """X posts matching ``query`` (X advanced-search syntax) from ``since`` up to ``until``."""
        method, endpoint, params, body = x_request(provider, query, since, until, limit, ranking)
        call = await self.call(endpoint, method=method, params=params, body=body)
        items = _NORMALIZERS[provider](call.data, datetime.now(timezone.utc)) if call.ok else []
        return TregSearch(call=call, items=items)

    async def mcp_tool(self, name: str, arguments: dict, timeout_s: float = 30) -> Optional[dict]:
        """One tool of Treg's MCP server (``catalog_search``, ``catalog_get``, ``balance`` ...): its structured
        answer, or ``None`` on failure."""
        if not self.configured:
            return None
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json, text/event-stream"}
        payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        try:
            async with self._client(timeout_s) as client:
                resp = await client.post(f"{self.base_url}/mcp/", headers=headers, json=payload)
            result = resp.json()["result"]
            if result.get("structuredContent"):
                return result["structuredContent"]
            return json.loads(result["content"][0]["text"])
        except Exception as exc:  # noqa: BLE001
            logger.warning({"message": "treg_mcp_failed", "tool": name, "error": str(exc)})
            return None

    async def balance_usd(self) -> Optional[float]:
        """The team's prepaid balance through Treg's MCP ``balance`` tool; ``None`` on failure."""
        if not self.configured:
            return None
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json, text/event-stream"}
        payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "balance", "arguments": {}}}
        try:
            async with self._client(30) as client:
                resp = await client.post(f"{self.base_url}/mcp/", headers=headers, json=payload)
            content = resp.json()["result"]["structuredContent"]
            return int(content["balance_micro"]) / 1_000_000
        except Exception as exc:  # noqa: BLE001
            logger.warning({"message": "treg_balance_failed", "error": str(exc)})
            return None


class LadderAttempt(BaseModel):
    """One rung tried by ``first_usable``."""

    rung: str
    status_code: int
    n_items: int
    n_in_window: int
    cost_usd: float
    usable: bool
    reason: Optional[str] = None


class LadderResult(BaseModel):
    """The first usable answer, or the best unusable one, and every attempt in order."""

    search: Optional[TregSearch] = None
    served_by: Optional[str] = None      # the rung that answered usably; None when none did
    attempts: list[LadderAttempt] = Field(default_factory=list)

    @property
    def usable(self) -> bool:
        return self.served_by is not None

    @property
    def cost_usd(self) -> float:
        return sum(a.cost_usd for a in self.attempts)


async def first_usable(
    rungs: list[tuple[str, Callable[[], Awaitable[TregSearch]]]],
    start: date,
    end: date,
    min_items: int = 3,
    dated_only: bool = True,
) -> LadderResult:
    """Run ``rungs`` in order; stop at the first with ``min_items`` results dated ``start..end``
    (``dated_only=False``: ``min_items`` results whatever their dates).

    A rung is unusable when its call failed (any non-2xx, including a local or provider 429,
    a 402 out-of-balance, a 503 exhausted pool), raised, or returned too few dated results.
    When no rung is usable the answer with the most dated results is returned with
    ``served_by=None``, so the caller can take it or go to its own last resort.
    """
    attempts: list[LadderAttempt] = []
    best: Optional[TregSearch] = None
    best_n = -1
    for name, run in rungs:
        try:
            found = await run()
        except Exception as exc:  # noqa: BLE001 - a broken rung is just an unusable rung
            attempts.append(LadderAttempt(rung=name, status_code=0, n_items=0, n_in_window=0, cost_usd=0.0,
                                          usable=False, reason=f"{type(exc).__name__}: {exc}"[:200]))
            continue
        dated = len(found.in_window(start, end)) if dated_only else len(found.items)
        usable = found.ok and dated >= min_items
        if found.ok:
            reason = None if usable else f"{dated} dated in window, need {min_items}"
        else:
            reason = f"http {found.call.status_code}: {(found.call.error or '')[:120]}"
        attempts.append(LadderAttempt(rung=name, status_code=found.call.status_code, n_items=len(found.items),
                                      n_in_window=dated, cost_usd=found.call.cost_usd, usable=usable, reason=reason))
        if usable:
            return LadderResult(search=found, served_by=name, attempts=attempts)
        if dated > best_n:
            best, best_n = found, dated
    logger.warning({"message": "treg_ladder_exhausted", "attempts": [a.model_dump() for a in attempts]})
    return LadderResult(search=best, served_by=None, attempts=attempts)


def _error_text(data: Any) -> str:
    if isinstance(data, dict) and "detail" in data:
        return json.dumps(data["detail"], ensure_ascii=False)[:500]
    return (data if isinstance(data, str) else json.dumps(data, ensure_ascii=False))[:500]


def _report_cost(result: TregCall) -> None:
    """Attach Treg's charge and serving provider to the current Langfuse observation."""
    run = get_current_run_tree()
    if run is None:
        return
    try:
        run.add_metadata({
            "treg_endpoint": result.endpoint_id, "treg_status": result.status_code,
            "treg_cost_usd": result.cost_usd, "treg_served_by": result.served_by, "treg_call_id": result.call_id,
        })
    except Exception:  # noqa: BLE001 - telemetry must never break a call
        return


__all__ = [
    "LOCAL_RATE_LIMIT", "PROVIDER_LIMITS", "LadderAttempt", "LadderResult", "SlidingLimiter", "first_usable",
    "limiter_for", "NEWS_ENDPOINTS", "X_ENDPOINTS", "TregCall", "TregItem", "TregSearch", "TregService",
    "news_request", "normalize_anyapi_x", "normalize_exa", "normalize_keenable", "normalize_perplexity",
    "normalize_tavily",
    "normalize_tikhub_x", "normalize_tinyfish", "parse_published", "x_request",
]
