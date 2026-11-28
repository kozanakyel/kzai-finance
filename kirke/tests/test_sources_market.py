"""The market sources against their real services: shapes, recent dates and plausible ranges.

bitcoin-data.com allows 15 calls a day per IP; its answers are kept in process, so a test session
makes one call per endpoint. The IBIT test costs $0.04 through Treg and runs only with --paid.
"""
from __future__ import annotations

import asyncio
import re
from datetime import date, timedelta

import pytest

from app.shared.clock import today
from app.sources import bitcoin_chain, derivatives, ethereum, flows
from app.sources.bitcoin_chain import pct, span, table, value_on


def recent(day: str, days: int) -> bool:
    return date.fromisoformat(day) >= today() - timedelta(days=days)


def check_series(data: dict, key: str, low: float, high: float, fresh_days: int, min_rows: int = 20) -> list[float]:
    """The series is ordered, dated, recent and its ``key`` values sit between ``low`` and ``high``."""
    series = data["series"]
    dates = [r["date"] for r in series]
    assert len(series) >= min_rows and dates == sorted(dates) and len(set(dates)) == len(dates)
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in dates) and dates[-1] <= today().isoformat()
    values = [r[key] for r in series if r.get(key) is not None]
    assert values and recent(max(r["date"] for r in series if r.get(key) is not None), fresh_days), key
    assert all(low <= v <= high for v in values), (key, min(values), max(values))
    return values


def test_helpers():
    a, b = [("2026-01-01", 1.0), ("2026-01-02", 2.0)], [("2026-01-02", 5.0), ("2026-01-03", 6.0)]
    assert table({"a": a, "b": b}, 2) == [{"date": "2026-01-02", "a": 2.0, "b": 5.0},
                                          {"date": "2026-01-03", "a": None, "b": 6.0}]
    assert value_on(a, "2026-01-05") == 2.0 and value_on(a, "2025-12-31") is None
    assert pct(110.0, 100.0) == 10.0 and pct(1.0, None) is None and span(5) == 7 and span(10_000) == 400


async def test_bitcoin_on_chain_sources():
    cost, exchanges, activity, mining = await asyncio.gather(
        bitcoin_chain.cost_basis(), bitcoin_chain.exchange_flows(), bitcoin_chain.network_activity(),
        bitcoin_chain.mining_and_fees())
    assert cost.kind == "bitcoin_chain.cost_basis" and cost.url.startswith("https://")
    check_series(cost.data, "price_usd", 1_000, 1_000_000, 3, min_rows=300)
    check_series(cost.data, "realized_price_usd", 1_000, 500_000, 3)
    check_series(cost.data, "mvrv", 0.3, 6, 3)
    assert len(cost.data["series"]) <= 400
    latest = cost.data["latest"]
    assert latest["price_usd"] == pytest.approx(latest["realized_price_usd"] * latest["mvrv"], rel=0.01)
    if not cost.data["gaps"]:
        sth = cost.data["short_term_holder_cost"]
        assert recent(sth["date"], 16) and 1_000 < sth["value_usd"] < 1_000_000
        assert "seven days" in cost.data["note"]
    assert set(cost.data["summary"]) >= {"price_usd", "realized_price_usd", "mvrv"}
    assert cost.data["summary"]["mvrv"]["latest"]["value"] == latest["mvrv"]

    check_series(exchanges.data, "balance_btc", 500_000, 5_000_000, 3)
    check_series(exchanges.data, "net_btc", -300_000, 300_000, 3)
    row = exchanges.data["series"][-1]
    assert abs(row["inflow_btc"] - row["outflow_btc"] - row["net_btc"]) <= 1
    check_series(activity.data, "active_addresses", 100_000, 5_000_000, 3)
    check_series(activity.data, "transactions", 50_000, 3_000_000, 3)
    check_series(mining.data, "hash_rate_ehs", 100, 10_000, 3)
    check_series(mining.data, "fee_share_pct", 0, 100, 3)
    if not mining.data["gaps"]:
        assert -50 < mining.data["now"]["difficulty_adjustment"]["estimated_change_pct"] < 50


async def test_ethereum_sources():
    stables, tokens, network, ratio = await asyncio.gather(
        ethereum.stablecoins_on_ethereum(), ethereum.token_supplies(), ethereum.ethereum_network(), ethereum.eth_btc())
    check_series(stables.data, "usdt_bn", 10, 400, 2)
    check_series(stables.data, "usdc_bn", 5, 300, 2)
    assert stables.data["latest"]["usdt_plus_usdc_bn"] == pytest.approx(
        stables.data["latest"]["usdt_bn"] + stables.data["latest"]["usdc_bn"], abs=0.02)
    supply = tokens.data["total_supply"]
    assert supply["USDT"] > 1e10 and supply["USDC"] > 1e9 and 1_000 < supply["WBTC"] < 1_000_000
    if not tokens.data["gaps"]:
        assert recent(tokens.data["wbtc_supply_btc"]["date"], 5)
    assert 100 < network.data["eth_price"]["usd"] < 100_000 and 0.001 < network.data["eth_price"]["btc"] < 0.5
    assert network.data["gas_gwei"]["standard"] >= 0 and network.data["supply_eth"]["eth_supply"] > 1e8
    check_series(ratio.data, "value", 0.003, 0.3, 3, min_rows=300)
    assert ratio.data["series"][-1]["date"] < today().isoformat(), "the open candle is left out"


async def test_flow_sources():
    etf, premium, stables = await asyncio.gather(flows.etf_flows(), flows.coinbase_premium(), flows.stablecoin_supply())
    # the contract the crowd_vs_market chart reads
    assert etf.kind == "flows.etf_flows"
    assert all(set(r) >= {"date", "value"} and isinstance(r["value"], float) for r in etf.data["series"])
    values = check_series(etf.data, "value", -10_000, 10_000, 10, min_rows=40)
    assert any(v != 0 for v in values) and date.fromisoformat(etf.data["series"][0]["date"]) >= today() - timedelta(days=95)
    assert etf.data["streak"]["direction"] in ("inflow", "outflow", "flat") and etf.data["since_launch"]["net_btc"] > 0
    last5 = etf.data["series"][-5:]
    assert etf.data["sum_5_sessions"]["usd_million"] == pytest.approx(sum(r["value"] for r in last5), abs=3)
    check_series(premium.data, "value", -5, 5, 3, min_rows=300)
    check_series(premium.data, "mean_30d", -2, 2, 3)
    assert premium.data["days_positive_in_last_30"] + premium.data["days_negative_in_last_30"] <= 30
    check_series(stables.data, "value", 50, 2_000, 2, min_rows=300)


@pytest.mark.paid
async def test_ibit_holdings():
    """$0.04 through Treg: the latest IBIT holdings file and the one a week earlier."""
    ibit = await flows.ibit_holdings()
    assert 100_000 < ibit.data["btc_held"] < 3_000_000 and recent(ibit.data["as_of"], 14)
    assert ibit.data["earlier"]["as_of"] < ibit.data["as_of"] and abs(ibit.data["change_pct"]) < 30
    assert ibit.data["cost_usd"] <= 0.05
    print("IBIT", ibit.data)


async def test_derivatives_sources():
    funding, interest, lean, opts, liq = await asyncio.gather(
        derivatives.funding(), derivatives.open_interest(), derivatives.long_short(), derivatives.options(),
        derivatives.liquidations())
    check_series(funding.data, "binance_pct", -1, 1, 3, min_rows=60)
    assert funding.data["series"][-1]["date"] < today().isoformat(), "complete days only"
    check_series(interest.data, "binance_btc", 10_000, 1_000_000, 3)
    check_series(interest.data, "bybit_btc", 1_000, 1_000_000, 3, min_rows=100)
    check_series(lean.data, "accounts_long_pct", 5, 95, 3)
    check_series(lean.data, "top_positions_long_pct", 5, 95, 3)
    check_series(lean.data, "taker_buy_sell_ratio", 0.2, 5, 3)
    check_series(opts.data, "put_call_oi_ratio", 0.1, 10, 3)
    check_series(opts.data, "open_interest_btc", 1_000, 1_000_000, 3)
    longs = check_series(liq.data, "longs_usd_million", 0, 10_000, 3, min_rows=60)
    assert any(v > 0 for v in longs), "a quarter without a single long liquidated is not believable"
    assert liq.data["series"][-1]["date"] < today().isoformat()
    okx = liq.data["okx_recent"]
    assert okx is None or okx["BTC-USDT-SWAP"]["orders"] >= 0
    for datum in (funding, interest, lean, opts, liq):
        assert datum.kind.startswith("derivatives.") and datum.url.startswith("https://")
