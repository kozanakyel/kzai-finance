"""TregService: dates, request shapes, normalisers and the call contract — free tier, no network."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import httpx

from app.infra.services.treg_service import (
    TregService,
    news_request,
    normalize_anyapi_x,
    normalize_exa,
    normalize_keenable,
    normalize_tavily,
    normalize_tikhub_x,
    normalize_tinyfish,
    parse_published,
    x_request,
)

NOW = datetime(2026, 10, 18, 12, 0, tzinfo=timezone.utc)


# --- dates -----------------------------------------------------------------


def test_parse_published_absolute_formats():
    assert parse_published("2026-10-17T21:10:32Z", NOW) == datetime(2026, 10, 17, 21, 10, 32, tzinfo=timezone.utc)
    assert parse_published("2026-10-18T16:18:49+01:00", NOW) == datetime(2026, 10, 18, 15, 18, 49, tzinfo=timezone.utc)
    assert parse_published("2026-10-18T09:41:43.000Z", NOW).hour == 9
    assert parse_published("Sun, 18 Oct 2026 00:00:00 GMT", NOW) == datetime(2026, 10, 18, tzinfo=timezone.utc)
    assert parse_published("Sat Oct 17 18:24:37 +0000 2026", NOW) == datetime(2026, 10, 17, 18, 24, 37, tzinfo=timezone.utc)
    assert parse_published("2026-10-16", NOW) == datetime(2026, 10, 16, tzinfo=timezone.utc)
    assert parse_published(1792057693, NOW).date() == date(2026, 10, 15)
    assert parse_published("1792057693", NOW).date() == date(2026, 10, 15)


def test_parse_published_relative_and_unreadable():
    assert parse_published("53 minutes ago", NOW) == NOW - timedelta(minutes=53)
    assert parse_published("1 day ago", NOW) == NOW - timedelta(days=1)
    assert parse_published("an hour ago", NOW) == NOW - timedelta(hours=1)
    assert parse_published("yesterday", NOW) == NOW - timedelta(days=1)
    for bad in (None, "", "sometime soon", "n/a"):
        assert parse_published(bad, NOW) is None


# --- request builders --------------------------------------------------------


def test_news_request_widens_the_window_by_a_day_each_side():
    method, endpoint, params, body = news_request("tinyfish", "bitcoin", date(2026, 10, 16), date(2026, 10, 17))
    assert (method, endpoint, body) == ("GET", "tinyfish.web.search.news", None)
    assert params["after_date"] == "2026-10-15" and params["before_date"] == "2026-10-18"
    assert params["fetch"] == "{}" and params["domain_type"] == "news"

    _, _, _, body = news_request("keenable", "bitcoin", date(2026, 10, 16), date(2026, 10, 16), full_text=False)
    assert body["published_after"] == "2026-10-15" and body["snippet_max_length"] == 10000

    _, endpoint, _, body = news_request("exa", "bitcoin", date(2026, 10, 16), date(2026, 10, 16), max_results=25)
    assert endpoint == "exa.web.search" and body["numResults"] == 10   # beyond 10 costs extra
    assert body["contents"] == {"text": True, "highlights": True}, "the whole article, not a cut highlight"

    _, endpoint, _, body = news_request("tavily", "bitcoin", date(2026, 10, 16), date(2026, 10, 16))
    assert endpoint == "tavily.web.search" and body["include_raw_content"] == "markdown"


def test_x_request_uses_exact_epoch_operators():
    _, endpoint, _, body = x_request("anyapi", "bitcoin min_faves:50", date(2026, 10, 16), date(2026, 10, 17))
    assert endpoint == "anyapi.x.search.posts"
    lo = int(datetime(2026, 10, 16, tzinfo=timezone.utc).timestamp())
    assert body["query"] == f"bitcoin min_faves:50 since_time:{lo} until_time:{lo + 86400}"
    method, _, params, body = x_request("tikhub", "bitcoin", date(2026, 10, 16), date(2026, 10, 17), ranking="Top")
    assert method == "GET" and body is None and params["search_type"] == "Top"


# --- normalisers -------------------------------------------------------------


def test_normalize_tinyfish_prefers_the_fetched_absolute_date():
    data = {"results": [
        {"title": "A", "url": "https://a", "date": "5 hours ago", "snippet": "s",
         "fetch": {"text": "full article", "published_date": "2026-10-17T21:10:32Z", "author": "Ann"}},
        {"title": "B", "url": "https://b", "date": "2 days ago", "snippet": "t", "fetch": {}},
        {"title": "C", "url": "https://c", "date": "sometime"},
    ]}
    a, b, c = normalize_tinyfish(data, NOW)
    assert a.published_at.date() == date(2026, 10, 17) and a.text == "full article" and a.author == "Ann"
    assert b.published_at.date() == date(2026, 10, 16) and b.text is None
    assert c.published_at is None


def test_normalize_keenable_exa_tavily():
    k = normalize_keenable({"results": [{"title": "K", "url": "u", "published_at": "2026-10-17T08:40:48Z",
                                         "snippet": "long"}]}, NOW)[0]
    assert k.provider == "keenable" and k.published_in(date(2026, 10, 17), date(2026, 10, 17))
    e = normalize_exa({"results": [{"title": "E", "url": "u", "publishedDate": "2026-10-18T00:00:00.000Z",
                                    "highlights": ["one", "two"]}]}, NOW)[0]
    assert e.snippet == "one ... two" and e.published_at.date() == date(2026, 10, 18)
    t = normalize_tavily({"results": [{"title": "T", "url": "u", "content": "c", "raw_content": "raw",
                                       "published_date": "Sun, 18 Oct 2026 00:00:00 GMT"}]}, NOW)[0]
    assert (t.snippet, t.text) == ("c", "raw")
    assert normalize_tavily({"detail": "error"}, NOW) == []


def test_normalize_x_providers():
    anyapi = {"output": {"data": {"items": [{
        "text": "BTC up", "url": "https://x.com/a/status/1", "createdUtc": 1792057693, "authorUsername": "a",
        "likeCount": 842, "retweetCount": 66, "authorFollowers": 3355, "authorVerified": True,
    }]}}}
    post = normalize_anyapi_x(anyapi, NOW)[0]
    assert post.author == "a" and post.metrics["likes"] == 842 and post.metrics["verified"] == 1
    assert post.published_at.date() == date(2026, 10, 15)

    tikhub = {"data": {"timeline": [
        {"type": "tweet", "tweet_id": "21", "screen_name": "AltcoinDaily", "favorites": 735, "retweets": 84,
         "replies": 70, "views": "77598", "created_at": "Sat Oct 17 18:24:37 +0000 2026", "text": "bull run?",
         "user_info": {"followers_count": 2000000}},
        {"type": "cursor", "value": "x"},
    ]}}
    (post,) = normalize_tikhub_x(tikhub, NOW)
    assert post.url == "https://x.com/AltcoinDaily/status/21" and post.metrics["views"] == 77598
    assert post.metrics["followers"] == 2000000 and post.published_at.hour == 18
    assert normalize_anyapi_x({"detail": "x"}, NOW) == [] and normalize_tikhub_x(None, NOW) == []


# --- the call contract --------------------------------------------------------


def _service(handler) -> TregService:
    return TregService(api_key="trg_test", transport=httpx.MockTransport(handler))


async def test_call_reads_cost_and_sends_no_cache():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["headers"], seen["body"] = str(request.url), request.headers, json.loads(request.content)
        return httpx.Response(200, json={"results": []},
                              headers={"X-Treg-Cost-Micro": "4000", "X-Treg-Served-By": "keenable.web.search"})

    result = await _service(handler).call("keenable.web.search", body={"query": "btc"}, max_cost_usd=0.01)
    assert result.ok and result.cost_micro == 4000 and result.cost_usd == 0.004
    assert result.served_by == "keenable.web.search"
    assert seen["url"] == "https://treg.to/call/keenable.web.search"
    assert seen["headers"]["x-treg-token"] == "trg_test" and seen["headers"]["cache-control"] == "no-cache"
    assert seen["headers"]["x-treg-route-max-cost"] == "0.010000" and seen["body"] == {"query": "btc"}


async def test_call_never_raises():
    def provider_error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(432, json={"detail": {"error": "This request exceeds your plan's set usage limit."}})

    result = await _service(provider_error).call("tavily.web.search", body={"query": "btc"})
    assert not result.ok and result.status_code == 432 and "usage limit" in result.error and result.cost_micro == 0

    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    result = await _service(broken).call("tinyfish.web.search.news", method="GET")
    assert not result.ok and result.status_code == 0 and "ConnectError" in result.error

    result = await TregService(api_key="").call("exa.web.search")
    assert result.status_code == 0 and "TREG_API_KEY" in result.error


async def test_news_search_normalises_only_a_good_answer():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.url.params["domain_type"] == "news"
        return httpx.Response(200, json={"results": [
            {"title": "A", "url": "https://a", "date": "1 hour ago", "fetch": {"published_date": "2026-10-16T10:00:00Z"}},
        ]}, headers={"X-Treg-Cost-Micro": "0"})

    found = await _service(handler).news_search("tinyfish", "bitcoin", date(2026, 10, 16), date(2026, 10, 16))
    assert found.ok and len(found.items) == 1 and len(found.in_window(date(2026, 10, 16), date(2026, 10, 16))) == 1

    def failing(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"detail": {"error": "provider_capacity_unavailable"}})

    empty = await _service(failing).news_search("exa", "bitcoin", date(2026, 10, 16), date(2026, 10, 16))
    assert not empty.ok and empty.items == []


async def test_balance_reads_the_mcp_tool():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/mcp/" and request.headers["authorization"] == "Bearer trg_test"
        return httpx.Response(200, json={"result": {"structuredContent": {"balance_micro": 10975990}}})

    assert await _service(handler).balance_usd() == 10.97599


# --- limits and the ladder ------------------------------------------------------

from app.infra.services.treg_service import (  # noqa: E402
    LOCAL_RATE_LIMIT,
    SlidingLimiter,
    TregCall,
    TregSearch,
    first_usable,
    limiter_for,
)


def test_sliding_limiter_counts_every_window():
    clock = [0.0]
    limiter = SlidingLimiter([(2, 10.0), (3, 100.0)], clock=lambda: clock[0])
    assert limiter.wait_needed(0.0) == 0.0
    limiter.stamps.extend([0.0, 1.0])
    assert limiter.wait_needed(1.0) == 9.0           # third call waits for the first to leave the 10 s window
    limiter.stamps.append(11.0)
    assert limiter.wait_needed(12.0) == 88.0          # the 100 s window is full until t=100
    assert limiter.wait_needed(200.0) == 0.0 and not limiter.stamps


async def test_limiter_refuses_rather_than_waiting_too_long():
    clock = [0.0]
    limiter = SlidingLimiter([(1, 60.0)], clock=lambda: clock[0])
    assert await limiter.acquire(max_wait_s=0)
    assert not await limiter.acquire(max_wait_s=5)    # next slot is 60 s away


def test_tinyfish_search_endpoints_share_one_published_limit():
    assert limiter_for("tinyfish.web.search") is limiter_for("tinyfish.web.search.news")
    assert limiter_for("tinyfish.web.search").windows == [(30, 60.0), (500, 3600.0)]
    assert limiter_for("tinyfish.web.fetch") is not limiter_for("tinyfish.web.search")
    assert limiter_for("keenable.web.search") is None


async def test_call_returns_local_429_without_sending(monkeypatch):
    sent = []
    service = _service(lambda request: sent.append(request) or httpx.Response(200, json={}))

    class Full:
        async def acquire(self, max_wait_s):
            return False

    monkeypatch.setattr("app.infra.services.treg_service.limiter_for", lambda endpoint_id: Full())
    result = await service.call("tinyfish.web.search.news", method="GET")
    assert result.status_code == 429 and result.error == LOCAL_RATE_LIMIT and sent == []


async def test_provider_429_is_retried_once():
    replies = [httpx.Response(429, json={"detail": {"error": "share_busy", "retry_after_s": 0}}),
               httpx.Response(200, json={"results": []}, headers={"X-Treg-Cost-Micro": "7000"})]
    result = await _service(lambda request: replies.pop(0)).call("exa.web.search", body={"query": "q"})
    assert result.ok and result.cost_micro == 7000 and replies == []

    always = lambda request: httpx.Response(429, json={"detail": {"error": "busy", "retry_after_s": 0}})  # noqa: E731
    result = await _service(always).call("exa.web.search", body={"query": "q"})
    assert result.status_code == 429 and not result.ok


def _found(status: int, dates: list[str], cost_micro: int = 0) -> TregSearch:
    items = normalize_keenable({"results": [{"title": d, "url": f"https://x/{i}", "published_at": d}
                                            for i, d in enumerate(dates)]}, NOW)
    return TregSearch(call=TregCall(endpoint_id="e", status_code=status, cost_micro=cost_micro,
                                    error=None if status == 200 else "boom"), items=items if status == 200 else [])


async def test_first_usable_walks_the_ladder_in_order():
    day = date(2026, 10, 16)
    called = []

    def rung(name, result):
        async def run():
            called.append(name)
            if isinstance(result, Exception):
                raise result
            return result
        return name, run

    in_window = ["2026-10-16T10:00:00Z"] * 3
    ladder = await first_usable([
        rung("tinyfish", _found(429, [])),                                   # rate-limited
        rung("broken", RuntimeError("socket")),                              # raised
        rung("keenable", _found(200, ["2026-10-10T10:00:00Z"] * 5 + in_window[:1], 4000)),  # too few in window
        rung("exa", _found(200, in_window, 7000)),
        rung("tavily", _found(200, in_window)),
    ], day, day, min_items=3)
    assert ladder.usable and ladder.served_by == "exa" and called == ["tinyfish", "broken", "keenable", "exa"]
    assert [a.usable for a in ladder.attempts] == [False, False, False, True]
    assert ladder.attempts[0].reason.startswith("http 429") and "RuntimeError" in ladder.attempts[1].reason
    assert ladder.attempts[2].reason == "1 dated in window, need 3"
    assert round(ladder.cost_usd, 6) == 0.011


async def test_first_usable_returns_the_best_when_nothing_is_usable():
    day = date(2026, 10, 16)

    async def one():
        return _found(200, ["2026-10-16T10:00:00Z"])

    async def two():
        return _found(200, ["2026-10-16T10:00:00Z"] * 2)

    ladder = await first_usable([("a", one), ("b", two)], day, day, min_items=3)
    assert not ladder.usable and ladder.served_by is None and len(ladder.search.items) == 2
