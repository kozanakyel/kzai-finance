"""The capital flows desk's tools: US spot ETF flows, IBIT's holdings, the Coinbase premium and the
supply of dollar stablecoins. Each tool files its answer as evidence.
"""
from __future__ import annotations

from pydantic_ai.toolsets import FunctionToolset

from app.sources import flows
from app.tools.base import Ctx, filed
from app.tools.bitcoin_chain import windowed


async def etf_flows(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Net flow of all US spot bitcoin ETFs per trading day, in BTC and in USD millions (BTC times
    that day's close). The feed runs one to two business days behind: always give the date of the
    latest session. Returns the latest session, the current run of inflow or outflow sessions, the
    last 5 and 20 sessions summed, the net flow since launch, the deepest and largest 20-session
    sums, yardsticks, the last 14 sessions and, over the window, the flow summed in USD millions
    ("value") and in BTC with the number of inflow and outflow sessions.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "bitcoin-data.com", lambda: windowed(ctx, flows.etf_flows, start, end, sums=("value", "btc")))


async def ibit_holdings(ctx: Ctx, compare_days: int = 7) -> dict:
    """BlackRock's IBIT, the largest US spot bitcoin ETF: bitcoin held and net assets on its latest
    holdings file, and the change in bitcoin held since the file ``compare_days`` earlier (IBIT's
    own net flow in BTC). Costs $0.02 a call through Treg, two calls with a comparison: use it only
    when IBIT itself matters, as a check on etf_flows.

    Args:
        compare_days: Days back for the comparison, 1 to 90; 0 for the latest file only (one call).
    """
    return await filed(ctx, "Financial Datasets through Treg", lambda: flows.ibit_holdings(compare_days))


async def coinbase_premium(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """The Coinbase premium: Coinbase's BTC-USD close over Binance's BTC-USDT close (corrected for
    USDT's own price), in percent per day, with its 30-day mean. Positive: US buyers are paying up;
    negative: US selling or weak US demand. Daily values are noisy: lead with the 30-day mean.
    Returns the latest day, how many of the last 30 days were positive and negative, yardsticks, the
    last 14 days and, over the window, the mean daily premium and the change in the 30-day mean.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "Coinbase and Binance", lambda: windowed(
        ctx, flows.coinbase_premium, start, end, levels=("mean_30d",), means=("value",)))


async def stablecoin_supply(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Dollar stablecoins circulating on every chain per day (DefiLlama), USD billions: dollars
    already inside crypto, ready to buy. Returns the latest supply, its 1, 7, 30 and 90 day change,
    yardsticks for the supply and its rolling 30-day change, the last 14 days and the change over
    the window ("value" is the supply).

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "DefiLlama", lambda: windowed(ctx, flows.stablecoin_supply, start, end, levels=("value",)))


toolset = FunctionToolset([etf_flows, ibit_holdings, coinbase_premium, stablecoin_supply])
