"""The market, macro, calendar, mood and KZAI sources against their real services, the price ladder's
fallback, and the indicator arithmetic."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

from app.kzai.sources import kzai_day_route, kzai_route
from app.sources import calendar, macro, news, prices, sentiment
from app.sources.indicators import ema, percent_change, realized_volatility, rsi, sma
from app.shared.logger import ascii_safe

TIINGO = [{"ticker": "btcusd", "priceData": [
    {"date": "2026-11-13T00:00:00+00:00", "open": 71450.1, "high": 71900.0, "low": 67100.5, "close": 68242.8, "volume": 25000.1},
    {"date": "2026-11-14T00:00:00+00:00", "open": 68242.8, "high": 68383.1, "low": 63276.7, "close": 64121.4, "volume": 21912.5}]}]
TWELVE = {"meta": {"symbol": "BTC/USD", "interval": "1day"}, "status": "ok", "values": [
    {"datetime": "2026-11-15", "open": "64150.01", "high": "66132.01", "low": "62006", "close": "64815.11"},
    {"datetime": "2026-11-14", "open": "68314.01", "high": "68446.21", "low": "63320", "close": "64150"}]}


def test_indicators():
    closes = [float(v) for v in range(1, 31)]
    assert sma(closes, 20) == 20.5 and sma(closes, 31) is None
    assert ema(closes, 20) is not None and ema([1.0], 20) is None
    assert rsi(closes) == 100.0 and rsi([5.0] * 30) == 50.0 and rsi(closes[::-1]) == 0.0
    assert rsi([1.0, 2.0]) is None
    assert percent_change([100.0, 110.0], 1) == 10.0 and percent_change([100.0], 1) is None
    wave = [100, 102, 101, 105, 103, 108, 107, 111, 109, 112, 110, 115, 113, 118, 116, 120]
    assert 50 < rsi([float(v) for v in wave]) < 100
    assert realized_volatility([100.0] * 40, 30) == 0.0 and realized_volatility([100.0, 101.0], 30) is None
    assert 0 < realized_volatility([100.0 + (i % 2) for i in range(40)], 30) < 2


def test_pairs_and_the_treg_rungs_parse():
    assert prices.pair("btc") == "BTCUSDT" and prices.pair("BTCUSDT") == "BTCUSDT" and prices.pair("ETHBTC") == "ETHBTC"
    assert prices.split("btc") == ("BTC", "USD") and prices.split("ETHBTC") == ("ETH", "BTC")
    tiingo = prices.parse_tiingo(TIINGO)
    assert [c["time"][:10] for c in tiingo] == ["2026-11-13", "2026-11-14"] and tiingo[-1]["close"] == 64121.4
    twelve = prices.parse_twelvedata(TWELVE)
    assert [c["time"][:10] for c in twelve] == ["2026-11-14", "2026-11-15"], "Twelve Data answers newest first"
    try:
        prices.parse_twelvedata({"status": "error", "message": "out of credits"})
        raise AssertionError("an error answer was read as prices")
    except Exception as exc:  # noqa: BLE001
        assert "out of credits" in str(exc)


async def test_candles_quote_and_indicators():
    daily, hourly, quote, ind = await asyncio.gather(prices.standard_candles("BTC", "1d"), prices.standard_candles("btc", "1h"),
                                                     prices.quote("BTC"), prices.indicators("BTC", "1d"))
    assert daily.data["provider"] == "Binance" and len(daily.data["candles"]) == prices.STANDARD_LIMIT["1d"]
    times = [c["time"] for c in daily.data["candles"]]
    assert times == sorted(times) and len(set(times)) == len(times)
    assert len(hourly.data["candles"]) == prices.STANDARD_LIMIT["1h"]
    assert quote.data["price_usd"] > 1000 and quote.source in ("CoinGecko", "Binance 24-hour ticker")
    assert 0 <= ind.data["rsi14"] <= 100 and ind.data["sma200"] > 0 and ind.data["sma_200_week"] > 0
    assert ind.data["all_time_high"]["high"] > ind.data["last_close"] and len(ind.data["rsi14_last_60_days"]) == 60
    assert ind.data["summary"]["latest"]["value"] == ind.data["last_close"]


async def test_the_ladder_falls_back_when_binance_fails(monkeypatch):
    async def down(symbol: str, interval: str, limit: int):
        raise RuntimeError("Binance is down")

    monkeypatch.setattr(prices, "RUNGS", (("Binance", down, lambda s: "https://www.binance.com/"),) + prices.RUNGS[1:2])
    provider, url, rows, failures = await prices.ladder("BTC", "1d", 10)
    assert provider == "Yahoo Finance" and "yahoo.com" in url and failures[0].startswith("Binance")
    assert 8 <= len(rows) <= 10 and rows[-1]["close"] > 1000


async def test_macro_sources():
    dgs10, cpi, quotes, versus, panel = await asyncio.gather(
        macro.fred_series("DGS10"), macro.fred_series("CPIAUCSL", units="pc1"), macro.quotes(list(macro.MACRO_SYMBOLS)),
        macro.btc_vs_assets((date.today() - timedelta(days=30)).isoformat(), date.today().isoformat()), macro.rates_panel())
    assert dgs10.data["series_id"] == "DGS10" and 0 < dgs10.data["summary"]["latest"]["value"] < 20
    assert len(dgs10.data["series"]) <= 400 and dgs10.url.endswith("/DGS10")
    assert "year" in cpi.data["units"] and -5 < cpi.data["summary"]["latest"]["value"] < 20
    assert {q["symbol"] for q in quotes.data["quotes"]} == set(macro.MACRO_SYMBOLS)
    assert all(q["last_close"] > 0 for q in quotes.data["quotes"] if "error" not in q)
    names = {a["name"] for a in versus.data["assets"]}
    assert {"Bitcoin", "S&P 500", "gold"} <= names
    assert all(a["series"][0]["value"] == 100 for a in versus.data["assets"])
    assert -1 <= next(a for a in versus.data["assets"] if a["name"] == "S&P 500")["correlation_of_daily_moves_with_bitcoin"] <= 1
    assert panel.data["two_year_minus_fed_funds_bp"]["latest"]["value"] is not None
    print("versus:", versus.data["summary"])


async def test_calendar(run_state):
    """FRED answers for any window; the ForexFactory file rate-limits busy callers, and the calendar
    goes on without it and says so."""
    today = date.today()
    window = await calendar.events((today - timedelta(days=14)).isoformat(), (today + timedelta(days=6)).isoformat())
    assert window.data["releases"], "weekly jobless claims alone fall in any three weeks"
    assert all(r["release"] in calendar.KEY_RELEASES for r in window.data["releases"])
    if window.data["failed"]:
        assert all(f.startswith("ForexFactory") for f in window.data["failed"]) and window.data["this_week_events"] == []
    else:
        week = await calendar.week_events()          # the run's one fetch, shared
        assert week.data["n_events"] == len(week.data["events"]) and all(e["impact"] == "High" for e in week.data["events"])
    print("calendar:", [(r["date"], r["what"]) for r in window.data["releases"]], window.data["this_week_events"][:2],
          window.data["failed"])


async def test_mood_and_headlines():
    fear, feed = await asyncio.gather(sentiment.fear_greed(), news.headlines("bitcoin", None, 5))
    assert 0 <= fear.data["summary"]["latest"]["value"] <= 100 and len(fear.data["series"]) == 400
    assert len(fear.data["last_14_days"]) == 14 and fear.data["latest_label"]
    assert feed.data["items"] and all("bitcoin" in f"{i['title']} {i['summary']}".lower() for i in feed.data["items"])
    assert len(feed.data["failed_feeds"]) < len(news.FEEDS)
    for datum in (fear, feed):
        print(f"{datum.source:<40} {ascii_safe(str(datum.data))[:90]}")


PRESS_XML = """<rss><channel><title>"bitcoin" - Google News</title>
<item><title>Bitcoin Drops on NSA Encryption Warning - WSJ</title><link>https://news.google.com/a</link>
<pubDate>Thu, 03 Dec 2026 14:00:00 GMT</pubDate><source url="https://www.wsj.com">WSJ</source></item>
<item><title>Bitcoin plunges on AI cryptography fears - CNBC</title><link>https://news.google.com/b</link>
<pubDate>Fri, 04 Dec 2026 09:30:00 GMT</pubDate><source url="https://www.cnbc.com">CNBC</source></item>
<item><title>Trump Media meets margin call on bitcoin loan - Reuters</title><link>https://news.google.com/c</link>
<pubDate>Fri, 04 Dec 2026 18:00:00 GMT</pubDate><source url="https://www.reuters.com">Reuters</source></item>
</channel></rss>"""


def test_press_parse_and_summary():
    items = news.parse_press(PRESS_XML)
    assert [i["outlet"] for i in items] == ["WSJ", "CNBC", "Reuters"]
    assert items[0]["title"] == "Bitcoin Drops on NSA Encryption Warning" and items[0]["published_at"] == "2026-12-03T14:00:00+00:00"
    out = news.press_summary(items, "nsa|encrypt|cryptograph|ai")
    assert out["n_titles"] == 3 and out["match"]["titles"] == 2 and out["match"]["share"] == 0.667
    assert [o["outlet"] for o in out["match"]["outlets"]] == ["WSJ", "CNBC"]
    assert out["match"]["first_published"] == "2026-12-03T14:00:00+00:00"
    assert all(t["titles"] >= 2 for t in out["top_terms"]) and "bitcoin" not in {t["term"] for t in out["top_terms"]}


async def test_press_headlines_window():
    datum = await news.press_headlines("bitcoin", "2026-11-29", "2026-12-05", "quantum|encrypt|cryptograph")
    assert datum.data["n_titles"] >= 10
    assert all("2026-11-29" <= i["published_at"][:10] <= "2026-12-05" for i in datum.data["items"])
    print("press:", datum.data["n_titles"], datum.data["match"]["titles"], datum.data["top_terms"][:5])


async def test_kzai_routes_as_sources():
    card, story = await asyncio.gather(kzai_route("scorecard"), kzai_day_route("story", "2026-11-01"))
    assert card.kind == "kzai.scorecard" and card.data["live_crowd"]["calls"]
    assert story.kind == "kzai.story" and story.data["copied"][0]["n"] == 6
