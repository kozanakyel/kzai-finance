"""The macro desk's tools: rates, the dollar, stocks and gold against Bitcoin, and the calendar.

FRED and Yahoo Finance are free; every answer carries the date of its last value, since FRED series
lag (Treasury yields a day or two, the broad dollar about a week, CPI over a month).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from pydantic_ai.toolsets import FunctionToolset

from app.evidence.log import Datum
from app.sources import calendar, macro
from app.tools.base import Ctx, failure, filed


def _window(ctx: Ctx, start: str | None, end: str | None) -> tuple[str, str]:
    lo = date.fromisoformat(start) if start else ctx.deps.window_start
    hi = date.fromisoformat(end) if end else ctx.deps.window_end
    if lo > hi:
        raise ValueError("start must be on or before end")
    return lo.isoformat(), hi.isoformat()


async def fred_series(ctx: Ctx, series_id: str, yoy: bool = False) -> dict[str, Any]:
    """One US economic series from FRED over the last two years: its title and units, a summary (the latest
    value and its date, a week, a month and a quarter before, the two-year range and percentile, the last
    time it was this high or low) and the series (you see its last points). Useful ids: DGS10 and DGS2
    (10- and 2-year Treasury yields, %), DFF (fed funds rate, %), DFII10 (10-year real yield, %), T10Y2Y,
    DTWEXBGS (broad dollar), CPIAUCSL (CPI; use yoy for inflation), VIXCLS, WALCL (Fed balance sheet),
    M2SL, UNRATE, BAMLH0A0HYM2 (high-yield spread), NFCI.

    Args:
        series_id: the FRED id, e.g. DGS10.
        yoy: the change from a year earlier (%) instead of the level, e.g. for CPI (default false).
    """
    sid = series_id.upper().strip()
    return await filed(ctx, "FRED", lambda: macro.fred_series(sid, units="pc1") if yoy else macro.fred_series(sid))


async def market_quotes(ctx: Ctx, symbols: str = "^GSPC,^IXIC,GC=F,DX-Y.NYB,^TNX") -> dict[str, Any]:
    """The last US close of market symbols from Yahoo Finance and each one's change over a day, a week, a
    month and a year (%), with its percentile over two years. ^GSPC = S&P 500, ^IXIC = Nasdaq, GC=F = gold,
    DX-Y.NYB = dollar index (DXY), ^TNX = 10-year yield (%), ^VIX = VIX, CL=F = crude oil.

    Args:
        symbols: comma-separated Yahoo symbols (default the S&P 500, Nasdaq, gold, the dollar index and the 10-year yield).
    """
    wanted = [s.strip() for s in symbols.split(",") if s.strip()][:10]
    if not wanted:
        return failure("Yahoo Finance", "give at least one symbol")
    return await filed(ctx, "Yahoo Finance", lambda: macro.quotes(wanted))


async def _btc_vs_assets(start: str, end: str) -> Datum:
    datum = await macro.btc_vs_assets(start, end)
    data = {**datum.data, "assets": [{k: v for k, v in a.items() if k != "series"} for a in datum.data["assets"]]}
    return Datum(datum.source, datum.url, data, kind="macro.btc_vs_assets")


async def btc_vs_assets(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """Bitcoin against the S&P 500, the Nasdaq, gold and the US dollar index over a window: each one's change
    (%) from its first close in the window to its last, its low and high indexed to 100 at the start, and
    the correlation of its daily moves with Bitcoin's (with how many days were compared). Stocks trade on
    weekdays only.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure("Bitcoin against other assets", str(exc))
    return await filed(ctx, "Bitcoin against other assets", lambda: _btc_vs_assets(lo, hi))


async def rates(ctx: Ctx) -> dict[str, Any]:
    """US rates and the dollar in one answer, each with its summary (latest value and date, a week, a month
    and a quarter before, two-year range): the 10-year and 2-year Treasury yields and the fed funds rate (%),
    the 2-year minus fed funds gap and the 10-year minus 2-year curve (basis points), and the dollar index
    (DXY). A 2-year yield under the policy rate means the bond market expects cuts."""
    return await filed(ctx, "US rates and the dollar", macro.rates_panel)


async def economic_calendar(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """Key US data releases in a window (CPI, jobs, GDP, PCE, PPI, retail sales, jobless claims, consumer
    sentiment) from FRED's release calendar, and for days of the current week the high-impact US events with
    their time (UTC), forecast and previous value from ForexFactory, including Fed speeches and FOMC days.
    Use it to check whether a move fell on a data day, and to name the coming week's events.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end); may lie in the coming week.
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure("Economic calendar", str(exc))
    if date.fromisoformat(hi) - date.fromisoformat(lo) > timedelta(days=62):
        return failure("Economic calendar", "keep the window to two months at most")
    return await filed(ctx, "Economic calendar", lambda: calendar.events(lo, hi))


toolset = FunctionToolset([fred_series, market_quotes, btc_vs_assets, rates, economic_calendar])
