"""Capital moving into and out of bitcoin: US spot ETF flows, IBIT's holdings, the Coinbase premium
(US buying pressure) and the supply of dollar stablecoins on every chain.

bitcoin-data.com gives the ETF flows in BTC (one to two business days behind; 15 calls a day per
IP, so its answers are also kept in process), Financial Datasets through Treg gives IBIT's
holdings ($0.02 a call), Coinbase and Binance give the candles, DefiLlama the stablecoins.

``etf_flows`` is a contract: its data has ``"series": [{"date": "YYYY-MM-DD", "value": <daily net
flow in USD millions>, ...}]``, which the crowd_vs_market chart reads.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.evidence.log import Datum
from app.infra import http
from app.infra.treg import TregService
from app.sources.bitcoin_chain import BGEOMETRICS_PAGE, bgeometrics, days_before, pct, span, table, utc_day
from app.sources.cache import DAILY, source
from app.sources.ethereum import changes, llama_stablecoins
from app.sources.prices import BINANCE_SPOT
from app.sources.series import diff, rolling_mean, rolling_sum, streak, summarize
from app.shared.clock import today
from app.shared.errors import ExternalAPIError, MissingKeyError

COINBASE = "https://api.exchange.coinbase.com/products"
ETF_START = datetime(2024, 1, 1, tzinfo=timezone.utc)     # the US spot ETFs began trading on 2024-01-11


@source()
async def btc_daily_closes() -> Datum:
    """Binance BTC-USDT daily closes since 2024-01-01; the last one is the day in progress.
    Made once per run and shared by the flow sources."""
    start_ms = int(ETF_START.timestamp() * 1000)
    closes: dict[str, float] = {}
    for _ in range(4):
        rows = await http.get_json(f"{BINANCE_SPOT}/klines", params={"symbol": "BTCUSDT", "interval": "1d",
                                                                   "startTime": start_ms, "limit": 1000})
        closes |= {utc_day(r[0]): float(r[4]) for r in rows}
        if len(rows) < 1000:
            break
        start_ms = int(rows[-1][0]) + 1
    if not closes:
        raise ExternalAPIError("Binance returned no BTCUSDT candles")
    return Datum("Binance", "https://www.binance.com/en/trade/BTC_USDT", {"closes": closes})


ETF_NOTE = ("Net flow of all US spot bitcoin ETFs per trading day, as bitcoin-data.com reports it in BTC; the dollars "
            "are Kirke's arithmetic: BTC times Binance's close that day, in USD millions. Positive: money came in. "
            "The feed runs one to two business days behind, so the latest session is not yesterday.")


@source(ttl=DAILY)
async def etf_flows(days: int = 90) -> Datum:
    """US spot bitcoin ETFs' net flow per trading day in BTC and USD millions, with the current
    streak, 5 and 20 session sums and the flow since launch."""
    days = span(days)
    rows, closes = await asyncio.gather(bgeometrics("/v1/etf-flow-btc"), btc_daily_closes())
    close = closes.data["closes"]
    btc = sorted((r["d"], float(r["etfFlow"])) for r in rows if r.get("d") and r.get("etfFlow") not in (None, ""))
    usd = [(d, v * close[d] / 1e6) for d, v in btc if d in close]
    if len(usd) < 20:
        raise ExternalAPIError("bitcoin-data.com returned too few ETF flow sessions")
    btc_by_day = dict(btc)
    outflows, inflows = streak(usd, negative=True), streak(usd, negative=False)

    def last(n: int) -> dict[str, Any]:
        part = usd[-n:]
        return {"from": part[0][0], "to": part[-1][0], "btc": round(sum(btc_by_day[d] for d, _ in part)),
                "usd_million": round(sum(v for _, v in part))}

    roll20 = rolling_sum(usd, 20)
    low, high = min(roll20, key=lambda p: p[1]), max(roll20, key=lambda p: p[1])
    d0, u0 = usd[-1]
    first = days_before(d0, days - 1)
    direction = "outflow" if outflows else ("inflow" if inflows else "flat")
    return Datum("bitcoin-data.com (BGeometrics) ETF flows; dollars at Binance's daily close", BGEOMETRICS_PAGE, {
        "note": ETF_NOTE,
        "latest_session": {"date": d0, "btc": round(btc_by_day[d0], 1), "usd_million": round(u0, 1)},
        "streak": {"direction": direction, "sessions": outflows or inflows},
        "sum_5_sessions": last(5), "sum_20_sessions": last(20),
        "since_launch": {"first_session": btc[0][0], "sessions": len(btc), "net_btc": round(sum(v for _, v in btc))},
        "deepest_20_session_outflow": {"to": low[0], "usd_million": round(low[1])},
        "largest_20_session_inflow": {"to": high[0], "usd_million": round(high[1])},
        "summary": {"daily_usd_million": summarize(usd, 0, 1100), "sum_20_sessions_usd_million": summarize(roll20, 0, 1100)},
        "series": [{"date": d, "value": round(v, 1), "btc": round(btc_by_day[d], 1)} for d, v in usd if d >= first]})


async def _index_fund(ticker: str, as_of: str | None = None) -> dict[str, Any]:
    """One fund's bitcoin holding from Financial Datasets through Treg ($0.02 a call)."""
    treg = TregService()
    if not treg.configured:
        raise MissingKeyError("TREG_API_KEY")
    params: dict[str, Any] = {"ticker": ticker, "limit": 1, **({"as_of": as_of} if as_of else {})}
    call = await treg.call("financialdatasets.index-funds", method="GET", params=params, max_cost_usd=0.03)
    if not call.ok or not isinstance(call.data, dict):
        raise ExternalAPIError(f"Treg financialdatasets.index-funds answered {call.status_code}: {(call.error or '')[:160]}")
    fund = call.data.get("fund") or {}
    coin = next((h for h in call.data.get("holdings") or [] if str(h.get("ticker") or "").upper() == "BTC"), None)
    if coin is None or not fund.get("as_of"):
        raise ExternalAPIError(f"Financial Datasets has no bitcoin holding for {ticker}")
    return {"as_of": fund["as_of"], "name": fund.get("name"), "btc_held": float(coin["shares"]),
            "net_assets_usd": fund.get("total_net_assets"), "cost_usd": call.cost_usd}


@source(ttl=DAILY)
async def ibit_holdings(compare_days: int = 7) -> Datum:
    """BlackRock's IBIT, the largest US spot bitcoin ETF: bitcoin held and net assets on its latest
    filing, and the change since the filing ``compare_days`` earlier (0: no comparison).
    Financial Datasets through Treg, $0.02 a call: two calls with a comparison."""
    compare_days = max(0, min(int(compare_days), 90))
    latest = await _index_fund("IBIT")
    earlier = None
    if compare_days:
        earlier = await _index_fund("IBIT", (date.fromisoformat(latest["as_of"]) - timedelta(days=compare_days)).isoformat())
    data: dict[str, Any] = {
        "note": "Bitcoin IBIT holds, from the fund's daily holdings file; a change in it is IBIT's own net flow in BTC.",
        "fund": latest["name"], "ticker": "IBIT", "as_of": latest["as_of"], "btc_held": round(latest["btc_held"], 2),
        "net_assets_usd_bn": round(latest["net_assets_usd"] / 1e9, 2) if latest["net_assets_usd"] else None,
        "cost_usd": round(latest["cost_usd"] + (earlier["cost_usd"] if earlier else 0), 4)}
    if earlier:
        data["earlier"] = {"as_of": earlier["as_of"], "btc_held": round(earlier["btc_held"], 2)}
        data["change_btc"] = round(latest["btc_held"] - earlier["btc_held"], 2)
        data["change_pct"] = pct(latest["btc_held"], earlier["btc_held"], 3)
    return Datum("Financial Datasets (iShares holdings file), through Treg",
                 "https://www.ishares.com/us/products/333011/ishares-bitcoin-trust-etf", data)


async def _coinbase_closes(product: str, days: int) -> dict[str, float]:
    """Coinbase daily closes for ``product`` over the last ``days`` days (at most 300 candles a call)."""
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    closes: dict[str, float] = {}
    while days > 0:
        chunk = min(days, 299)
        start = end - timedelta(days=chunk)
        rows = await http.get_json(f"{COINBASE}/{product}/candles", params={"granularity": 86400, "start": start.isoformat(),
                                                                          "end": end.isoformat()})
        closes |= {utc_day(r[0]): float(r[4]) for r in rows}
        end, days = start, days - chunk
    return closes


@source(ttl=DAILY)
async def coinbase_premium(days: int = 400) -> Datum:
    """Coinbase's BTC price over Binance's, in percent, per day, with its 30-day mean: a gauge of
    US buying pressure."""
    days = span(days)
    need = days + 31
    cb, usdt, closes = await asyncio.gather(_coinbase_closes("BTC-USD", need), _coinbase_closes("USDT-USD", need),
                                            btc_daily_closes())
    binance, now = closes.data["closes"], today().isoformat()
    premium = [(d, (cb[d] / (binance[d] * usdt[d]) - 1) * 100) for d in sorted(cb) if d < now and d in binance and d in usdt]
    if len(premium) < 31:
        raise ExternalAPIError("Coinbase and Binance candles do not overlap enough for a premium")
    mean30 = rolling_mean(premium, 30)
    last30 = [v for _, v in premium[-30:]]
    note = ("Coinbase BTC-USD close over Binance BTC-USDT close, corrected for USDT's own price on Coinbase, in percent. "
            "Positive: bitcoin costs more on Coinbase, the main US venue, so US buyers are paying up; negative: US "
            "selling or weak US demand. Daily values are noisy: read the 30-day mean.")
    return Datum("Coinbase and Binance daily candles, premium computed by Kirke", "https://www.coinbase.com/price/bitcoin", {
        "note": note,
        "latest": {"date": premium[-1][0], "premium_pct": round(premium[-1][1], 3), "mean_30d_pct": round(mean30[-1][1], 3)},
        "days_positive_in_last_30": sum(v > 0 for v in last30), "days_negative_in_last_30": sum(v < 0 for v in last30),
        "summary": {"premium_pct": summarize(premium, 3), "mean_30d_pct": summarize(mean30, 3)},
        "series": table({"value": premium, "mean_30d": mean30}, days, {"value": 3, "mean_30d": 3})})


@source(ttl=DAILY)
async def stablecoin_supply(days: int = 400) -> Datum:
    """Dollar stablecoins circulating on every chain per day (DefiLlama), USD billions, with 1, 7,
    30 and 90 day changes and the rolling 30-day change."""
    days = span(days)
    supply = await llama_stablecoins("all")
    change30 = diff(supply, 30)
    note = ("Dollar stablecoins circulating on every chain, USD billions (DefiLlama). Rising supply: dollars arriving in "
            "crypto, ready to buy; falling: dollars leaving. The latest day is DefiLlama's snapshot so far today.")
    return Datum("DefiLlama stablecoins", "https://defillama.com/stablecoins", {
        "note": note, "latest": {"date": supply[-1][0], "supply_usd_bn": round(supply[-1][1], 2)},
        "change_usd_bn": changes(supply, (1, 7, 30, 90)),
        "summary": {"supply_usd_bn": summarize(supply, 2), "change_30d_usd_bn": summarize(change30, 2)},
        "series": table({"value": supply, "change_30d": change30}, days, {"value": 3, "change_30d": 3})})
