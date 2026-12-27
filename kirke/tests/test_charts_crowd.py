"""Every crowd chart loads through its spec's loader (the run's stored KZAI days, the same sources the
crowd desk's tools call) and draws an SVG and a PNG in the brand theme."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from app.charts.crowd import CHARTS
from app.kzai.temperaments import has_persona_code
from app.shared.errors import ExternalAPIError
from app.tools import crowd

END = date(2026, 11, 14)
PNG = b"\x89PNG\r\n\x1a\n"


def _check(image, kind: str) -> None:
    assert image.kind == kind
    assert image.svg.startswith("<svg") and "viewBox" in image.svg and "<text" in image.svg
    assert f"chart-{kind}" in image.svg
    assert image.png[:8] == PNG and len(image.png) > 5000


@pytest.mark.parametrize("kind,variant", [(k, v) for k, spec in CHARTS.items() for v in (spec.variants or (None,))
                                          if (k, v) != ("crowd_vs_market", "etf") and k != "altcoin_crowds"])
async def test_crowd_chart_draws(run_state, kind, variant):
    spec = CHARTS[kind]
    start = END - timedelta(days=spec.default_days)
    datum = await spec.load(run_state, start, END, variant)
    assert datum.kind == f"crowd.{kind}" and datum.url and isinstance(datum.data.get("summary"), dict)
    assert datum.url.startswith("https://kzai.org/"), datum.url
    assert "kzai-api" not in datum.url and "api.kzai.org" not in datum.url
    assert not has_persona_code(json.dumps(datum.data, ensure_ascii=False))
    _check(spec.draw(datum.data, start, END, variant), kind)
    print(kind, variant, json.dumps(datum.data["summary"])[:160])


async def test_altcoin_crowds_draws_three_rows_and_marks_splits(run_state, monkeypatch):
    """The altcoin arenas start on 2026-12-19, so the stored Bitcoin week stands in for them here:
    Ethereum as the same days, Starknet with every verdict turned bearish, so the crowds split."""
    import copy

    from app.charts import crowd as charts_crowd
    from app.kzai.days import days_of

    btc = await days_of(run_state)

    async def fake_days(symbol, start=None, end=None):
        days = [d for d in btc if str(start) <= d["run"]["simulation_date"] <= str(end)]
        if symbol == "STRKUSDT":
            days = copy.deepcopy(days)
            for d in days:
                d["run"]["verdict"] = "bearish"
        return days

    monkeypatch.setattr(charts_crowd, "coin_days", fake_days)
    spec = CHARTS["altcoin_crowds"]
    start = END - timedelta(days=spec.default_days)
    datum = await spec.load(run_state, start, END, None)
    assert datum.kind == "crowd.altcoins"
    assert datum.data["summary"]["days_stored"] == {"bitcoin": 7, "ethereum": 7, "starknet": 7}
    assert {s["date"] for s in datum.data["splits"]} == {r["date"] for r in datum.data["by_day"]
                                                        if r["bitcoin"]["verdict"] != "bearish"}
    _check(spec.draw(datum.data, start, END, None), "altcoin_crowds")


@pytest.mark.parametrize("kind", ["said_vs_did", "net_flow", "sell_source", "crowd_vs_market"])
async def test_a_long_window_still_draws(run_state, kind):
    spec = CHARTS[kind]
    start = date(2026, 10, 4)
    datum = await spec.load(run_state, start, END, None)
    assert len(datum.data["days"]) == 42
    _check(spec.draw(datum.data, start, END, None), kind)


async def test_similar_days_draws_the_desks_own_result(ctx):
    answer = await crowd.similar_days(ctx, focus="2026-11-14", min_read_bearish=30, verdict="neutral")
    spec = CHARTS["similar_days"]
    datum = await spec.load(ctx.deps, END - timedelta(days=60), END, None)
    assert datum.data["from_evidence"] == answer["evidence"] and datum.data["method"] == "condition"
    _check(spec.draw(datum.data, END - timedelta(days=60), END, None), "similar_days")


async def test_crowd_beside_the_etf_flow(run_state):
    """The one etf_flows call of this test session (bitcoin-data.com allows 15 a day per address)."""
    spec = CHARTS["crowd_vs_market"]
    start = END - timedelta(days=spec.default_days)
    try:
        datum = await spec.load(run_state, start, END, "etf")
    except ExternalAPIError as exc:
        if "used up" in str(exc) or "429" in str(exc):
            pytest.skip(f"bitcoin-data.com's daily allowance is spent: {exc}")
        raise
    assert datum.data["variant"] == "etf" and datum.data["market"] == "etf_net_flow_usd_million"
    assert datum.data["n_days_both_known"] >= 5, "the ETFs trade on weekdays"
    _check(spec.draw(datum.data, start, END, "etf"), "crowd_vs_market")
    print("crowd vs ETFs:", datum.data["summary"])


async def test_sell_source_chart_shows_the_stop_losses(run_state):
    spec = CHARTS["sell_source"]
    datum = await spec.load(run_state, date(2026, 11, 8), END, None)
    assert datum.data["summary"]["stop_loss_share_pct"] == 94.4
    assert "stop-loss" in spec.draw(datum.data, date(2026, 11, 8), END, None).svg


async def test_a_window_without_days_fails_clearly(run_state):
    with pytest.raises(ValueError):
        await CHARTS["net_flow"].load(run_state, date(2020, 1, 1), date(2020, 1, 7), None)
