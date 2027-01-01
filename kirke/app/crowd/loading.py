"""Fill the run's SQL record (app/crowd/record.py) from KZAI's stored days and the public market sources."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Awaitable

from app.crowd.record import Record
from app.evidence.log import Datum
from app.kzai.coins import ALTCOINS, COINS, coin_days
from app.kzai.client import kzai_get
from app.sources import derivatives, flows, news, prices, sentiment

if TYPE_CHECKING:
    from app.runtime.state import RunState

HOURS = 1000          # the most hourly candles one call returns: about six weeks
# column of the market table -> (source, field of its series)
_MARKET = {
    "etf_net_usd_million": ("etf", "value"), "coinbase_premium_pct": ("premium", "value"),
    "funding_pct": ("funding", "binance_pct"), "open_interest_usd_bn": ("interest", "binance_usd_bn"),
    "longs_liquidated_usd_million": ("liquidations", "longs_usd_million"),
    "shorts_liquidated_usd_million": ("liquidations", "shorts_usd_million"), "fear_greed": ("mood", "value"),
}
MARKET_SOURCE = ("Binance, Coinbase, bitcoin-data.com, Gate.io and Alternative.me daily series, queried by Kirke",
                 "https://www.binance.com/en/trade/BTC_USDT")


async def _try(state: "RunState", name: str, call: Awaitable[Datum]) -> Datum | None:
    try:
        return await call
    except Exception as exc:  # noqa: BLE001 - the letter goes on without one market series
        state.notes.append(f"market series {name} is missing: {type(exc).__name__}: {exc}"[:200])
        return None


def market_days(daily: Datum | None, series: dict[str, Datum | None]) -> dict[str, dict[str, Any]]:
    """One row per UTC day: Binance's close and every other series' value for that day."""
    rows: dict[str, dict[str, Any]] = {}
    closes = prices.daily_closes(daily) if daily else []
    for i, (day, close) in enumerate(closes):
        before = closes[i - 1][1] if i else None
        rows[day[:10]] = {"close": close, "change_pct": round((close / before - 1) * 100, 2) if before else None}
    for column, (name, field) in _MARKET.items():
        datum = series.get(name)
        for point in (datum.data.get("series") or []) if datum else []:
            if point["date"] in rows:
                rows[point["date"]][column] = point.get(field)
    return rows


async def _papers(state: "RunState") -> dict[str, dict[str, Any]]:
    """The crowd's newspaper of each day of the week."""
    days = [str(state.window_start + timedelta(days=i)) for i in range((state.window_end - state.window_start).days + 1)]
    found = await asyncio.gather(*(kzai_get("newspaper", d) for d in days), return_exceptions=True)
    missing = [d for d, f in zip(days, found) if isinstance(f, BaseException)]
    if missing:
        state.notes.append(f"the crowd's newspaper is missing for {', '.join(missing)}")
    return {d: f[1] for d, f in zip(days, found) if not isinstance(f, BaseException)}


async def load_record(state: "RunState") -> Record:
    """The run's record up to its last day: Bitcoin's stored days, the altcoin crowds and the market."""
    end = state.window_end
    (daily, hourly, etf, premium, funding, interest, liquidated, mood), altcoins, story, papers = await asyncio.gather(
        asyncio.gather(
            _try(state, "daily price", prices.candles("BTC", "1d", 150)),
            _try(state, "hourly price", prices.candles("BTC", "1h", HOURS)),
            _try(state, "ETF flows", flows.etf_flows(120)), _try(state, "Coinbase premium", flows.coinbase_premium(120)),
            _try(state, "funding", derivatives.funding(120)), _try(state, "open interest", derivatives.open_interest(120)),
            _try(state, "liquidations", derivatives.liquidations(120)), _try(state, "fear and greed", sentiment.fear_greed(150))),
        asyncio.gather(*(coin_days(COINS[c][0], None, end) for c in ALTCOINS)),
        _try(state, "the week's headlines", news.week_story(str(state.window_start), str(end))), _papers(state))
    state.story = story
    hours = [(c["time"], c["close"]) for c in hourly.data["candles"]] if hourly else []
    market = market_days(daily, {"etf": etf, "premium": premium, "funding": funding, "interest": interest,
                                 "liquidations": liquidated, "mood": mood})
    return Record({"bitcoin": state.days, **dict(zip(ALTCOINS, altcoins))}, market, hours, end=end,
                  press=story.data["items"] if story else None, papers=papers)
