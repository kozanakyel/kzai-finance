"""Every context chart loads through its spec's loader (the same sources the macro and news desks call)
and draws an SVG and a PNG in the brand theme. search_interest draws the news desk's own evidence; one
Google Trends call (about $0.001) files it."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from app.charts.context import CHARTS
from app.shared.errors import BudgetExceeded
from app.tools import news

PNG = b"\x89PNG\r\n\x1a\n"


def _check(image, kind: str) -> None:
    assert image.kind == kind
    assert image.svg.startswith("<svg") and "viewBox" in image.svg and "<text" in image.svg
    assert f"chart-{kind}" in image.svg
    assert image.png[:8] == PNG and len(image.png) > 5000


@pytest.mark.parametrize("kind", ["btc_vs_assets", "rates_dollar", "fear_greed"])
async def test_context_chart_draws(run_state, kind):
    spec = CHARTS[kind]
    end = run_state.window_end
    start = end - timedelta(days=spec.default_days)
    datum = await spec.load(run_state, start, end, None)
    assert datum.url and isinstance(datum.data.get("summary"), dict)
    _check(spec.draw(datum.data, start, end, None), kind)
    print(kind, json.dumps(datum.data["summary"])[:180])


async def test_btc_vs_assets_on_a_long_window(run_state):
    spec = CHARTS["btc_vs_assets"]
    start, end = date.today() - timedelta(days=200), date.today()
    datum = await spec.load(run_state, start, end, None)
    assert {a["name"] for a in datum.data["assets"]} >= {"Bitcoin", "S&P 500", "gold", "US dollar index"}
    _check(spec.draw(datum.data, start, end, None), "btc_vs_assets")


async def test_search_interest_draws_the_news_desks_evidence(ctx):
    filed = await news.search_interest(ctx, "bitcoin, buy bitcoin")
    assert filed["ok"], filed
    used = ctx.deps.searches_used
    spec = CHARTS["search_interest"]
    end = ctx.deps.window_end
    datum = await spec.load(ctx.deps, end - timedelta(days=spec.default_days), end, None)
    assert datum.data["from_evidence"] == filed["evidence"] and ctx.deps.searches_used == used, "no second paid call"
    assert set(datum.data["by_keyword"]) == {"bitcoin", "buy bitcoin"}
    _check(spec.draw(datum.data, end - timedelta(days=spec.default_days), end, None), "search_interest")


async def test_search_interest_respects_the_budget(run_state):
    run_state.max_searches = 0
    with pytest.raises(BudgetExceeded):
        await CHARTS["search_interest"].load(run_state, date.today() - timedelta(days=365), date.today(), None)
