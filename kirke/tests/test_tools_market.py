"""The market desks' tools: each files its source as evidence with the window figures added, and a
bad argument comes back as an answer, never as an exception."""
from __future__ import annotations

import asyncio

import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from app.tools import bitcoin_chain, derivatives, ethereum, flows
from app.tools.bitcoin_chain import window_figures

TOOLS = {
    bitcoin_chain: {"cost_basis", "exchange_flows", "network_activity", "mining_and_fees"},
    ethereum: {"stablecoins_on_ethereum", "token_supplies", "ethereum_network", "eth_btc"},
    flows: {"etf_flows", "ibit_holdings", "coinbase_premium", "stablecoin_supply"},
    derivatives: {"funding_rates", "open_interest", "long_short", "options_put_call", "liquidations"},
}


def ok(answer: dict) -> dict:
    assert answer["ok"] is True, answer
    assert answer["evidence"].startswith("E") and answer["retrieved_at"].endswith("UTC")
    assert len(answer["data"].get("series") or []) <= 14, "an agent sees only the tail of a series"
    return answer["data"]


async def test_toolsets_name_their_tools():
    probe = RunContext(deps=None, model=TestModel(), usage=RunUsage())
    for module, names in TOOLS.items():
        tools = await module.toolset.get_tools(probe)
        assert set(tools) == names
        for name, tool in tools.items():
            schema = tool.tool_def.parameters_json_schema
            assert "ctx" not in schema["properties"] and len(tool.tool_def.description or "") > 150, name
            for argument in schema["properties"].values():
                assert argument.get("description"), f"{name} has an argument the model cannot read about"


def test_window_figures():
    rows = [{"date": f"2026-11-{d:02d}", "level": float(d), "flow": float(d - 5), "rate": 0.5} for d in range(1, 11)]
    w = window_figures(rows, "2026-11-03", "2026-11-07", levels=("level",), sums=("flow",), means=("rate",))
    assert (w["from"], w["to"], w["rows"]) == ("2026-11-03", "2026-11-07", 5)
    assert w["level"]["change"] == 4.0 and w["level"]["change_pct"] == pytest.approx(133.33)
    assert w["flow_sum"] == {"sum": 0.0, "days": 5, "days_above_zero": 2, "days_below_zero": 2}
    assert w["rate_mean"]["mean"] == 0.5
    assert "no rows" in window_figures(rows, "2025-01-01", "2025-01-31", levels=("level",))["note"]


async def test_bitcoin_chain_tools(ctx):
    cost, exchanges, activity, mining = await asyncio.gather(
        bitcoin_chain.cost_basis(ctx), bitcoin_chain.exchange_flows(ctx), bitcoin_chain.network_activity(ctx),
        bitcoin_chain.mining_and_fees(ctx))
    window = ok(cost)["window"]
    assert window["from"] >= str(ctx.deps.window_start) and window["price_usd"]["change_pct"] is not None
    assert ok(exchanges)["window"]["net_btc_sum"]["days"] >= 3
    assert ok(activity)["window"]["active_addresses_mean"]["mean"] > 0
    assert ok(mining)["window"]["fees_btc_sum"]["sum"] > 0
    spring = ok(await bitcoin_chain.exchange_flows(ctx, "2026-03-01", "2026-03-31"))["window"]
    assert spring["from"] == "2026-03-01" and spring["to"] == "2026-03-31" and spring["rows"] == 31
    assert len(ctx.deps.log.rows) == 5


async def test_ethereum_tools(ctx):
    stables, tokens, network, ratio = await asyncio.gather(
        ethereum.stablecoins_on_ethereum(ctx), ethereum.token_supplies(ctx), ethereum.ethereum_network(ctx),
        ethereum.eth_btc(ctx))
    assert ok(stables)["window"]["usdt_bn"]["end"] > 0
    assert ok(tokens)["total_supply"]["WBTC"] > 0
    assert ok(network)["eth_price"]["btc"] > 0
    assert ok(ratio)["window"]["value"]["end"] > 0


async def test_flow_tools(ctx):
    etf, premium, stables = await asyncio.gather(flows.etf_flows(ctx), flows.coinbase_premium(ctx),
                                                 flows.stablecoin_supply(ctx))
    data = ok(etf)
    sessions = [r for r in data["series"] if str(ctx.deps.window_start) <= r["date"] <= str(ctx.deps.window_end)]
    if sessions:
        assert data["window"]["value_sum"]["sum"] == pytest.approx(sum(r["value"] for r in sessions), abs=0.5)
    assert ok(premium)["window"]["value_mean"]["days"] >= 3
    assert ok(stables)["window"]["value"]["end"] > 50


@pytest.mark.paid
async def test_ibit_tool(ctx):
    """$0.02 through Treg: the latest file only."""
    data = ok(await flows.ibit_holdings(ctx, compare_days=0))
    assert data["btc_held"] > 100_000 and "earlier" not in data


async def test_derivatives_tools(ctx):
    answers = await asyncio.gather(derivatives.funding_rates(ctx), derivatives.open_interest(ctx),
                                   derivatives.long_short(ctx), derivatives.options_put_call(ctx),
                                   derivatives.liquidations(ctx))
    funding, interest, lean, opts, liq = (ok(a) for a in answers)
    assert funding["window"]["binance_pct_mean"]["days"] >= 3
    assert interest["window"]["bybit_btc"]["end"] > 0
    assert 0 < lean["window"]["accounts_long_pct_mean"]["mean"] < 100
    assert opts["window"]["put_call_oi_ratio_mean"]["mean"] > 0
    assert liq["window"]["longs_usd_million_sum"]["sum"] >= 0


async def test_a_bad_argument_is_an_answer(ctx):
    answer = await bitcoin_chain.cost_basis(ctx, start="2026-13-45")
    assert answer["ok"] is False and "YYYY-MM-DD" in answer["error"]
    answer = await derivatives.funding_rates(ctx, start="2026-11-10", end="2026-11-01")
    assert answer["ok"] is False and "after" in answer["error"]
    assert not ctx.deps.log.rows
