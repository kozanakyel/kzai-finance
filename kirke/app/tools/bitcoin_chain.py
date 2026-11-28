"""The Bitcoin on-chain desk's tools: what coins cost their holders, exchange flows, network
activity, mining and fees. Each files its source's answer as evidence and hands the desk the data
with its evidence id.

``windowed`` is shared by every market desk's tools: it adds a ``window`` block to a source's
answer (the change of each level, and the sum or mean of each daily flow, between two days: the
run's window unless the desk names another), so no model adds up a column.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any, Awaitable, Callable

from pydantic_ai.toolsets import FunctionToolset

from app.evidence.log import Datum
from app.sources import bitcoin_chain
from app.sources.series import change
from app.tools.base import Ctx, filed


def _day(value: str | None, fallback: date) -> str:
    if not value or not value.strip():
        return fallback.isoformat()
    try:
        return date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        raise ValueError(f"{value!r} is not a day in the form YYYY-MM-DD") from None


def window_figures(rows: list[dict[str, Any]], start: str, end: str, levels: tuple[str, ...] = (),
                   sums: tuple[str, ...] = (), means: tuple[str, ...] = ()) -> dict[str, Any]:
    """Over the rows dated ``start`` to ``end``: the change of each level, the sum of each flow and
    the mean of each rate."""
    inside = [r for r in rows if start <= r["date"] <= end]
    if not inside:
        span = f"{rows[0]['date']} to {rows[-1]['date']}" if rows else "empty"
        return {"from": start, "to": end, "note": f"no rows between {start} and {end}; the series runs {span}"}
    out: dict[str, Any] = {"from": inside[0]["date"], "to": inside[-1]["date"], "rows": len(inside)}
    for name in levels:
        out[name] = change([(r["date"], r[name]) for r in rows if r.get(name) is not None], start, end)
    for name in sums:
        values = [r[name] for r in inside if r.get(name) is not None]
        out[f"{name}_sum"] = {"sum": round(sum(values), 3), "days": len(values),
                              "days_above_zero": sum(v > 0 for v in values),
                              "days_below_zero": sum(v < 0 for v in values)} if values else None
    for name in means:
        values = [r[name] for r in inside if r.get(name) is not None]
        out[f"{name}_mean"] = {"mean": round(sum(values) / len(values), 4), "low": min(values), "high": max(values),
                               "days": len(values)} if values else None
    return out


async def windowed(ctx: Ctx, fetch: Callable[[], Awaitable[Datum]], start: str | None, end: str | None, *,
                   levels: tuple[str, ...] = (), sums: tuple[str, ...] = (), means: tuple[str, ...] = ()) -> Datum:
    """Call a source and add its ``window`` block (the run's window unless ``start``/``end`` say
    otherwise). The source is called with its defaults, as a chart calls it, so a run fetches it once."""
    first, last = _day(start, ctx.deps.window_start), _day(end, ctx.deps.window_end)
    if first > last:
        raise ValueError(f"start {first} is after end {last}")
    datum = await fetch()
    window = window_figures(datum.data.get("series") or [], first, last, levels, sums, means)
    return replace(datum, data={**datum.data, "window": window})


async def cost_basis(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """What bitcoins cost their holders, against the price: the realized price (the average price at
    which every coin last moved, price / MVRV), MVRV, the short-term holders' cost (coins that moved
    within 155 days; this feed is about seven days late, so give its date) and the 200-week average.
    USD per BTC; MVRV is a ratio (below 1: the average holder is at a loss). Use it to say whether
    the average holder and the recent buyer are in profit, and how far the price is from those levels.
    Returns the latest values, yardsticks per figure (a week, a month and a quarter before, the
    two-year range and percentile), the last 14 daily rows and each figure's change over the window.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "CoinMetrics, bitcoin-data.com, Binance", lambda: windowed(
        ctx, bitcoin_chain.cost_basis, start, end, levels=("price_usd", "realized_price_usd", "mvrv", "sth_cost_usd")))


async def exchange_flows(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Bitcoin moving onto and off exchanges per day, in BTC, and the balance exchanges hold
    (CoinMetrics' labelled exchange wallets). Net = inflow minus outflow: positive means coins
    arrived, likely to be sold; negative means coins left for private wallets. Use it when selling
    pressure or accumulation is the question. Returns the latest day, 7 and 30 day net sums with
    yardsticks, the balance and its 7, 30 and 90 day change, the last 14 daily rows and, over the
    window, the summed inflow, outflow and net flow and the change in the balance.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "CoinMetrics", lambda: windowed(
        ctx, bitcoin_chain.exchange_flows, start, end, levels=("balance_btc",),
        sums=("inflow_btc", "outflow_btc", "net_btc")))


async def network_activity(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Use of the Bitcoin network per day: active addresses (distinct addresses that sent or received
    coins) and on-chain transactions, with 7-day averages (weekends are quieter). Use it to say
    whether the network is busier or quieter than usual. Returns the latest day, yardsticks for the
    7-day averages, the last 14 daily rows and, over the window, the change and the daily mean.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "CoinMetrics", lambda: windowed(
        ctx, bitcoin_chain.network_activity, start, end, levels=("active_addresses_7d_avg", "transactions_7d_avg"),
        means=("active_addresses", "transactions")))


async def mining_and_fees(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Miners and fees: hash rate in EH/s (noisy by the day, read the 7-day average), fees paid to
    miners per day in BTC and their share of miner revenue (CoinMetrics), plus fees in sat/vB, the
    mempool and the next difficulty adjustment as they stand now (mempool.space). Use it for miner
    stress or demand for block space. Returns the latest day, now, yardsticks, the last 14 daily rows
    and, over the window, the change in hash rate, the fees summed and the mean fee share.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "CoinMetrics, mempool.space", lambda: windowed(
        ctx, bitcoin_chain.mining_and_fees, start, end, levels=("hash_rate_ehs_7d_avg",), sums=("fees_btc",),
        means=("fee_share_pct", "hash_rate_ehs")))


toolset = FunctionToolset([cost_basis, exchange_flows, network_activity, mining_and_fees])
