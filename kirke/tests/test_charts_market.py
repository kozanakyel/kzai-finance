"""Every market chart kind and variant draws from real data, loaded the way the desks load it."""
from __future__ import annotations

from datetime import date, timedelta
from typing import get_args

import pytest

from app.charts.kinds import CHART_KINDS, ChartKind
from app.charts.market import CHARTS
from app.sources import bitcoin_chain, flows

PNG = b"\x89PNG\r\n\x1a\n"


def test_the_family_is_the_market_desks_kinds():
    mine = {kind for kind, (desk, _) in CHART_KINDS.items() if desk in ("bitcoin_chain", "ethereum", "flows", "derivatives")}
    assert set(CHARTS) == mine and set(CHARTS) <= set(get_args(ChartKind))
    assert all(spec.kind == kind and 7 <= spec.default_days <= 400 for kind, spec in CHARTS.items())


async def test_every_market_chart_draws(run_state):
    windows = {"default": None, "run window": (run_state.window_start, run_state.window_end)}
    for kind, spec in CHARTS.items():
        for variant in (None, *spec.variants):
            for name, window in windows.items():
                start, end = window or (run_state.window_end - timedelta(days=spec.default_days), run_state.window_end)
                datum = await spec.load(run_state, start, end, variant)
                image = spec.draw(datum.data, start, end, variant)
                where = f"{kind} {variant or ''} over the {name}"
                assert image.kind == kind, where
                assert image.svg.startswith("<svg") and "viewBox" in image.svg and "<text" in image.svg, where
                assert image.png[:8] == PNG and len(image.png) > 5_000, where


async def test_a_chart_draws_the_numbers_its_desk_read(run_state):
    """One run, one fetch: the chart loads the very datum the desk's tool filed."""
    start, end = run_state.window_end - timedelta(days=60), run_state.window_end
    assert await CHARTS["etf_flows"].load(run_state, start, end, None) is await flows.etf_flows()
    assert await CHARTS["exchange_flows"].load(run_state, start, end, None) is await bitcoin_chain.exchange_flows()


async def test_a_window_without_data_is_refused(run_state):
    spec = CHARTS["eth_btc"]
    datum = await spec.load(run_state, run_state.window_start, run_state.window_end, None)
    with pytest.raises(ValueError, match="no data between"):
        spec.draw(datum.data, date(2015, 1, 1), date(2015, 2, 1), None)
