"""The derivatives desk's tools: funding, open interest, long/short and taker flow, options and
liquidations. This is the real crowd's positioning, the counterpart of KZAI's simulated crowd.
Each tool files its answer as evidence.
"""
from __future__ import annotations

from pydantic_ai.toolsets import FunctionToolset

from app.sources import derivatives
from app.tools.base import Ctx, filed
from app.tools.bitcoin_chain import windowed


async def funding_rates(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Perpetual futures funding for BTC-USDT on Binance, Bybit and OKX, as the daily mean of each
    UTC day's settlements, in percent per 8 hours (annualized: x 3 x 365). Positive: longs pay
    shorts, leveraged buyers are crowding in; negative: shorts pay. Returns the latest complete day
    on each exchange, the rate Binance shows now for its next settlement, how many of the last 30
    days were positive and negative, yardsticks, the last 14 days and the mean per exchange over the
    window.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "Binance, Bybit, OKX", lambda: windowed(
        ctx, derivatives.funding, start, end, means=("binance_pct", "bybit_pct", "okx_pct")))


async def open_interest(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Open interest, the leverage in the market: Binance BTCUSDT in BTC and USD billions (30 days of
    history), Bybit BTCUSDT in BTC (200 days) and all OKX BTC contracts in USD billions (180 days).
    Read it in BTC; in USD it also moves with the price. Returns the latest values (and Binance's
    right now), the 7, 30 and 90 day change in percent, yardsticks, the last 14 days and the change
    over the window per exchange.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "Binance, Bybit, OKX", lambda: windowed(
        ctx, derivatives.open_interest, start, end, levels=("binance_btc", "bybit_btc", "okx_usd_bn")))


async def long_short(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """How futures traders lean, in percent long: all Binance BTCUSDT accounts (a head count, not
    money), Binance's largest accounts by count and by position size, and all OKX accounts (180
    days); plus the taker buy/sell ratio (aggressive buying over selling; above 1: buyers pay up).
    Binance keeps 30 days. Use it to set the real crowd's lean beside KZAI's. Returns the latest
    values, yardsticks, the last 14 days and, over the window, the mean and the change of each.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    shares = ("accounts_long_pct", "top_accounts_long_pct", "top_positions_long_pct", "okx_accounts_long_pct")
    return await filed(ctx, "Binance, OKX", lambda: windowed(
        ctx, derivatives.long_short, start, end, levels=shares, means=(*shares, "taker_buy_sell_ratio")))


async def options_put_call(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """BTC options on OKX per day: the put/call ratio of open interest (above 1: more protection
    held than upside bets) and of the day's volume, and open interest and volume in BTC. Returns
    the latest complete day, yardsticks, the last 14 days and, over the window, the mean ratios and
    the change in open interest.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "OKX", lambda: windowed(
        ctx, derivatives.options, start, end, levels=("put_call_oi_ratio", "open_interest_btc"),
        means=("put_call_oi_ratio", "put_call_volume_ratio")))


async def liquidations(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Forced closes of leveraged positions per day, longs and shorts in USD millions, on Gate.io's
    BTC_USDT perpetual: one venue, a gauge of which side was hurt, not the market's total. Plus
    what OKX's public feed shows for about the last day (say which hours it covers). Returns the
    latest day, 7 and 30 day sums, the largest day for each side, yardsticks, the last 14 days and
    the window's sums.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "Gate.io, OKX", lambda: windowed(
        ctx, derivatives.liquidations, start, end, sums=("longs_usd_million", "shorts_usd_million")))


toolset = FunctionToolset([funding_rates, open_interest, long_short, options_put_call, liquidations])
