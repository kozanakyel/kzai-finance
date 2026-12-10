"""The market, macro and news toolsets against their real services. Every answer is filed as evidence;
a paid tool takes one search from the run's budget and books its charge; a tool never raises.

The paid calls here (X, Reddit, YouTube, Google Trends, one page, a news search that usually stops at
the free TinyFish rung) cost about half a cent per run."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

from app.tools import macro, market, news

WEEK_AGO = (date.today() - timedelta(days=7)).isoformat()
TODAY = date.today().isoformat()


def _ok(answer: dict) -> dict:
    assert answer["ok"], answer
    assert answer["evidence"].startswith("E")
    return answer["data"]


def test_every_tool_tells_the_model_what_it_returns():
    names = set()
    for toolset in (market.toolset, macro.toolset, news.toolset):
        for name, tool in toolset.tools.items():
            assert name not in names, f"{name} is defined twice"
            names.add(name)
            assert len(tool.description) > 80, name
            for arg, schema in tool.function_schema.json_schema["properties"].items():
                assert schema.get("description"), f"{name}({arg}) has no description"
    for name in ("news_search", "x_posts", "reddit_posts", "read_page", "headlines", "press_headlines"):
        assert "untrusted" in next(t for ts in (news.toolset,) for n, t in ts.tools.items() if n == name).description


async def test_market_tools(ctx):
    now, daily, hourly, ind, bad = await asyncio.gather(
        market.price_now(ctx), market.candles(ctx, "1d", 30), market.candles(ctx, "1h", 24), market.indicators(ctx),
        market.candles(ctx, "2h"))
    assert _ok(now)["price_usd"] > 1000
    days = _ok(daily)
    assert days["n_candles"] == 30 and days["provider"] == "Binance" and days["summary"]["latest"]["value"] == days["last_close"]
    assert days["low"] <= days["last_close"] <= days["high"]
    assert _ok(hourly)["n_candles"] == 24 and "summary" not in hourly["data"]
    assert 0 <= _ok(ind)["rsi14"] <= 100
    assert bad["ok"] is False and "interval" in bad["error"]
    rows = [r for r in ctx.deps.log.rows.values() if r.kind == "prices.candles"]
    assert len(rows) == 2 and len(ctx.deps.memo) >= 3, "one fetch per interval, shared"


async def test_macro_tools(ctx):
    dgs10, cpi, quotes, versus, rates, cal = await asyncio.gather(
        macro.fred_series(ctx, "dgs10"), macro.fred_series(ctx, "CPIAUCSL", yoy=True), macro.market_quotes(ctx, "^GSPC,GC=F"),
        macro.btc_vs_assets(ctx, start=(date.today() - timedelta(days=30)).isoformat(), end=TODAY), macro.rates(ctx),
        macro.economic_calendar(ctx, start=WEEK_AGO, end=(date.today() + timedelta(days=6)).isoformat()))
    assert _ok(dgs10)["series_id"] == "DGS10" and len(dgs10["data"]["series"]) <= 14, "the agent sees the series' tail"
    assert "year" in _ok(cpi)["units"]
    assert [q["symbol"] for q in _ok(quotes)["quotes"]] == ["^GSPC", "GC=F"]
    assets = _ok(versus)["assets"]
    assert assets[0]["name"] == "Bitcoin" and all("series" not in a for a in assets)
    assert _ok(rates)["ten_year_yield_pct"]["latest"]["value"] > 0
    assert "releases" in _ok(cal) and "this_week_events" in cal["data"]
    wide = await macro.economic_calendar(ctx, start="2026-01-01", end=TODAY)
    assert wide["ok"] is False


async def test_free_news_tools(ctx):
    feed, fear = await asyncio.gather(news.headlines(ctx, days=7), news.fear_greed(ctx))
    assert _ok(feed)["items"] and all(i["published_at"] >= WEEK_AGO for i in feed["data"]["items"] if i["published_at"])
    assert 0 <= _ok(fear)["summary"]["latest"]["value"] <= 100
    assert ctx.deps.searches_used == 0, "free tools take nothing from the budget"


async def test_paid_news_tools(ctx):
    found, posts, reddit, videos, trends = await asyncio.gather(
        news.news_search(ctx, "bitcoin ETF outflows", start=WEEK_AGO, end=TODAY, max_results=5),
        news.x_posts(ctx, "bitcoin lang:en min_faves:200", start=(date.today() - timedelta(days=2)).isoformat(), end=TODAY, limit=10),
        news.reddit_posts(ctx, "Bitcoin", sort="top", window="week", limit=5),
        news.youtube_videos(ctx, "bitcoin price", limit=5), news.search_interest(ctx, "bitcoin, buy bitcoin"))
    articles = _ok(found)["articles"]
    assert articles and all(WEEK_AGO <= a["published_at"][:10] <= TODAY for a in articles)
    assert found["data"]["served_by"] in ("tinyfish", "tavily", "exa", "keenable")
    assert 0 < _ok(posts)["n_posts"] <= 10 and posts["data"]["posts"][0]["url"].startswith("https://x.com/")
    assert 0 < _ok(reddit)["n_posts"] <= 5 and all("author" not in p for p in reddit["data"]["posts"])
    assert 0 < _ok(videos)["n_videos"] <= 5
    interest = _ok(trends)
    assert interest["keywords"] == ["bitcoin", "buy bitcoin"] and 0 <= interest["summary"]["latest"]["value"] <= 100
    page = _ok(await news.read_page(ctx, articles[0]["url"]))
    assert page["chars"] > 200 and page["served_by"]
    assert ctx.deps.searches_used == 6
    assert ctx.deps.cost.data_usd.get("treg", 0) > 0, "Treg's charges are on the run's bill"
    print("paid data:", ctx.deps.cost.data_usd, "page via", page["served_by"])


async def test_the_budget_stops_paid_calls(ctx):
    ctx.deps.max_searches = 0
    for answer in await asyncio.gather(news.news_search(ctx, "bitcoin"), news.x_posts(ctx, "bitcoin"),
                                       news.search_interest(ctx), news.read_page(ctx, "https://example.com/")):
        assert answer["ok"] is False and "budget" in answer["error"]
    assert not ctx.deps.cost.data_usd


async def test_a_tool_never_raises(ctx):
    for answer in await asyncio.gather(macro.fred_series(ctx, "NOT_A_SERIES_ID"), macro.btc_vs_assets(ctx, start="15 Nov"),
                                       market.candles(ctx, "1d", 10, symbol="NOTACOIN"), market.indicators(ctx, "2h"),
                                       news.read_page(ctx, "file:///etc/passwd")):
        assert answer["ok"] is False and answer["error"], answer
