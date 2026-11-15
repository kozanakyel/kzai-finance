"""The ported data tools against their real services, and the indicator arithmetic."""
from __future__ import annotations

import asyncio

from desk.charts import catalogue
from desk.kzai.days import load_days, sync_days
from desk.market import macro, onchain, prices, sentiment
from desk.market.indicators import ema, percent_change, rsi, sma
from desk.research import web
from desk.shared.logger import ascii_safe


def test_indicators():
    closes = [float(v) for v in range(1, 31)]
    assert sma(closes, 20) == 20.5 and sma(closes, 31) is None
    assert ema(closes, 20) is not None and ema([1.0], 20) is None
    assert rsi(closes) == 100.0 and rsi([5.0] * 30) == 50.0 and rsi(closes[::-1]) == 0.0
    assert rsi([1.0, 2.0]) is None
    assert percent_change([100.0, 110.0], 1) == 10.0 and percent_change([100.0], 1) is None
    wave = [100, 102, 101, 105, 103, 108, 107, 111, 109, 112, 110, 115, 113, 118, 116, 120]
    assert 50 < rsi([float(v) for v in wave]) < 100


async def test_market_macro_and_mood_sources():
    price, candles, indicators, quotes, fred, fear, stable, news = await asyncio.gather(
        prices.get_price("BTC"), prices.get_klines("BTC", "1d", 5), prices.calc_indicators("BTC", "1d"),
        macro.get_yahoo_quote(list(macro.MACRO_SYMBOLS)), macro.get_fred_series("DGS10", 5),
        sentiment.get_fear_greed(7), onchain.get_stablecoin_flows(), sentiment.get_news("bitcoin", 5))
    assert price.data["symbol"] == "btc" and price.data["price_usd"] > 1000
    assert len(candles.data["candles"]) == 5 and candles.data["symbol"] == "BTCUSDT"
    assert 0 <= indicators.data["rsi14"] <= 100 and indicators.data["sma200"] > 0
    assert {q["symbol"] for q in quotes.data["quotes"]} == set(macro.MACRO_SYMBOLS)
    assert all(len(q["closes"]) > 10 for q in quotes.data["quotes"] if "error" not in q)
    assert fred.data["series_id"] == "DGS10" and len(fred.data["observations"]) == 5
    assert len(fear.data["days"]) == 7 and 0 <= fear.data["days"][0]["value"] <= 100
    assert stable.data["total_usd"] > 1e10
    assert news.data["items"] and all("bitcoin" in f"{i['title']} {i['summary']}".lower() for i in news.data["items"])
    for datum in (price, candles, indicators, quotes, fred, fear, stable, news):
        print(f"{datum.source:<40} {ascii_safe(str(datum.data))[:90]}")


async def test_web_search_and_page_reading():
    (found, search_cost), (page, _) = await asyncio.gather(
        web.web_search("bitcoin price this week", news=True, limit=3),
        web.scrape_page("https://alternative.me/crypto/fear-and-greed-index/"))
    assert found.data["results"] and all(r["url"] for r in found.data["results"])
    assert "Fear" in page.data["text"] and len(page.data["text"]) > 500
    print("search cost usd:", search_cost, "| page chars:", len(page.data["text"]), "via", page.data["provider"])


async def test_every_catalogue_chart_draws_in_both_languages():
    await sync_days()
    days = await load_days()
    start, end = days[-6]["run"]["simulation_date"], days[-1]["run"]["simulation_date"]
    from datetime import date

    for lang in ("tr", "en"):
        for kind in catalogue.KINDS:
            image, data = catalogue.render(kind, days, start=date.fromisoformat(start), end=date.fromisoformat(end), lang=lang)
            assert image.svg.startswith("<svg") and "viewBox" in image.svg and "<text" in image.svg
            assert image.png[:8] == b"\x89PNG\r\n\x1a\n" and len(image.png) > 5000
            assert data
    try:
        catalogue.render("candles", days, start=date.fromisoformat(start), end=date.fromisoformat(end), lang="en")
        raise AssertionError("a chart outside the catalogue was drawn")
    except ValueError:
        pass
