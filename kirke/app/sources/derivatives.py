"""Bitcoin derivatives: funding, open interest, how traders lean (long/short and taker flow), options
and liquidations. The real crowd's positioning, beside KZAI's simulated one.

Binance's public futures data is the main source (its ratio and open-interest histories keep only
30 days); Bybit and OKX are the cross-checks with longer histories; OKX's rubik statistics give the
options; Gate.io's contract statistics give daily liquidations by side, and OKX's public feed the
last day of liquidation orders. All free, no keys.
"""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from app.evidence.log import Datum
from app.infra import http
from app.sources.bitcoin_chain import days_before, pct, span, table, utc_day, value_on
from app.sources.cache import HOURLY, source
from app.sources.series import Series, rolling_mean, summarize
from app.shared.clock import today
from app.shared.errors import ExternalAPIError

FAPI = "https://fapi.binance.com"
OKX = "https://www.okx.com/api/v5"
BYBIT = "https://api.bybit.com/v5/market"
GATE = "https://api.gateio.ws/api/v4/futures/usdt"
SYMBOL = "BTCUSDT"
BINANCE_DATA_PAGE = "https://www.binance.com/en/futures/funding-history/perpetual/trading-data"
OKX_DAY_NOTE = "OKX's days run from 16:00 to 16:00 UTC; each OKX row is dated by the UTC day its period starts."


def _stamp(ms: float) -> str:
    return datetime.fromtimestamp(float(ms) / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


async def _okx(path: str, params: dict[str, Any]) -> list[Any]:
    answer = await http.get_json(f"{OKX}{path}", params=params)
    if str(answer.get("code")) != "0":
        raise ExternalAPIError(f"OKX {path} answered code {answer.get('code')}: {str(answer.get('msg'))[:120]}")
    return answer.get("data") or []


async def _bybit(path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    answer = await http.get_json(f"{BYBIT}{path}", params=params)
    if answer.get("retCode") != 0:
        raise ExternalAPIError(f"Bybit {path} answered {answer.get('retCode')}: {str(answer.get('retMsg'))[:120]}")
    return (answer.get("result") or {}).get("list") or []


def daily_mean(points: list[tuple[str, float]]) -> Series:
    """Values stamped through the day as one mean per complete UTC day (today is left out)."""
    days: dict[str, list[float]] = defaultdict(list)
    for d, v in points:
        days[d].append(v)
    now = today().isoformat()
    return [(d, sum(vs) / len(vs)) for d, vs in sorted(days.items()) if d < now]


def change_pcts(series: Series, ns: tuple[int, ...]) -> dict[str, float | None]:
    if not series:
        return {f"{n}_days": None for n in ns}
    d0, v0 = series[-1]
    return {f"{n}_days": pct(v0, value_on(series, days_before(d0, n))) if series[0][0] <= days_before(d0, n) else None
            for n in ns}


def _okx_complete(rows: list[list[str]]) -> list[list[str]]:
    """OKX daily rows whose period has ended, oldest first."""
    now_ms = time.time() * 1000
    return sorted((r for r in rows if int(r[0]) + 86_400_000 <= now_ms), key=lambda r: int(r[0]))


# ── funding ──────────────────────────────────────────────────────────────────

async def _binance_funding(days: int) -> list[tuple[str, float]]:
    """Every Binance BTCUSDT funding settlement of the last ``days`` days, in percent."""
    start_ms = int((time.time() - days * 86400) * 1000)
    settled: list[tuple[str, float]] = []
    for _ in range(4):
        rows = await http.get_json(f"{FAPI}/fapi/v1/fundingRate",
                                   params={"symbol": SYMBOL, "startTime": start_ms, "limit": 1000})
        settled += [(utc_day(r["fundingTime"]), float(r["fundingRate"]) * 100) for r in rows]
        if len(rows) < 500:
            break
        start_ms = int(rows[-1]["fundingTime"]) + 1
    return settled


@source(ttl=HOURLY)
async def funding(days: int = 90) -> Datum:
    """Perpetual funding rates per day on Binance, Bybit and OKX (BTC-USDT), in percent per 8 hours,
    with Binance's 7-day mean and the rate Binance shows now for its next settlement."""
    days = span(days)
    binance, bybit, okx, now = await asyncio.gather(
        _binance_funding(days + 40), _bybit("/funding/history", {"category": "linear", "symbol": SYMBOL, "limit": 200}),
        _okx("/public/funding-rate-history", {"instId": "BTC-USDT-SWAP", "limit": 100}),
        http.get_json(f"{FAPI}/fapi/v1/premiumIndex", params={"symbol": SYMBOL}), return_exceptions=True)
    if isinstance(binance, BaseException):
        raise binance
    gaps: list[str] = []
    daily = daily_mean(binance)
    if len(daily) < 8:
        raise ExternalAPIError("Binance returned too little funding history")
    mean7 = rolling_mean(daily, 7)
    columns: dict[str, Series] = {"binance_pct": daily, "binance_7d_mean_pct": mean7}
    latest: dict[str, Any] = {"date": daily[-1][0], "binance_pct": round(daily[-1][1], 4),
                              "binance_annualized_pct": round(daily[-1][1] * 3 * 365, 1),
                              "binance_7d_mean_pct": round(mean7[-1][1], 4)}
    for name, rows, stamp, rate in (("bybit", bybit, "fundingRateTimestamp", "fundingRate"),
                                    ("okx", okx, "fundingTime", "fundingRate")):
        if isinstance(rows, BaseException):
            gaps.append(f"{name} funding unavailable: {rows}")
            continue
        series = daily_mean([(utc_day(r[stamp]), float(r[rate]) * 100) for r in rows])
        if series:
            columns[f"{name}_pct"] = series
            latest[f"{name}_pct"] = round(series[-1][1], 4)
    now_block = None
    if isinstance(now, dict):
        now_block = {"binance_next_rate_pct": round(float(now["lastFundingRate"]) * 100, 4),
                     "next_settlement": _stamp(now["nextFundingTime"]), "mark_price_usd": round(float(now["markPrice"]), 1)}
    else:
        gaps.append(f"Binance premium index unavailable: {now}")
    last30 = [v for _, v in daily[-30:]]
    note = ("Funding is what longs pay shorts on perpetual futures every 8 hours (negative: shorts pay longs). Daily "
            "figures are the mean of that UTC day's settlements, in percent per 8 hours; annualized = x 3 x 365. "
            "Complete UTC days only. Positive and rising funding means leveraged buyers are crowding in.")
    page = "https://www.binance.com/en/futures/funding-history/perpetual/real-time-funding-rate"
    return Datum("Binance, Bybit and OKX perpetual funding", page, {
        "note": note, "latest": latest, "now": now_block,
        "days_negative_in_last_30": sum(v < 0 for v in last30), "days_positive_in_last_30": sum(v > 0 for v in last30),
        "summary": {"binance_pct": summarize(daily, 4), "binance_7d_mean_pct": summarize(mean7, 4)},
        "series": table(columns, days, dict.fromkeys(columns, 4)), "gaps": gaps})


# ── open interest ────────────────────────────────────────────────────────────

@source(ttl=HOURLY)
async def open_interest(days: int = 200) -> Datum:
    """Open interest in BTC perpetuals and futures: Binance (30 days of daily history), Bybit (200
    days) and all of OKX's BTC contracts (180 days, USD), with changes over 7, 30 and 90 days."""
    days = span(days, 200)
    hist, now, bybit, okx = await asyncio.gather(
        http.get_json(f"{FAPI}/futures/data/openInterestHist", params={"symbol": SYMBOL, "period": "1d", "limit": 30}),
        http.get_json(f"{FAPI}/fapi/v1/openInterest", params={"symbol": SYMBOL}),
        _bybit("/open-interest", {"category": "linear", "symbol": SYMBOL, "intervalTime": "1d", "limit": 200}),
        _okx("/rubik/stat/contracts/open-interest-volume", {"ccy": "BTC", "period": "1D"}), return_exceptions=True)
    gaps: list[str] = []
    columns: dict[str, Series] = {}
    if isinstance(hist, BaseException):
        gaps.append(f"Binance open interest history unavailable: {hist}")
    else:
        columns["binance_btc"] = sorted((utc_day(r["timestamp"]), float(r["sumOpenInterest"])) for r in hist)
        columns["binance_usd_bn"] = sorted((utc_day(r["timestamp"]), float(r["sumOpenInterestValue"]) / 1e9) for r in hist)
    if isinstance(bybit, BaseException):
        gaps.append(f"Bybit open interest unavailable: {bybit}")
    else:
        columns["bybit_btc"] = sorted((utc_day(r["timestamp"]), float(r["openInterest"])) for r in bybit)
    if isinstance(okx, BaseException):
        gaps.append(f"OKX open interest unavailable: {okx}")
    else:
        columns["okx_usd_bn"] = sorted((utc_day(r[0]), float(r[1]) / 1e9) for r in okx)
    columns = {k: v for k, v in columns.items() if v}
    if not columns:
        raise ExternalAPIError("no exchange returned open interest")
    note = ("Open interest: futures and perpetual contracts still open, the leverage in the market. Read it in BTC: in "
            "USD it also moves with the price. Binance keeps 30 days of daily history; Bybit's BTCUSDT perpetual covers "
            "200 days; OKX counts all its BTC contracts, in USD billions. " + OKX_DAY_NOTE)
    digits = {name: 3 if name.endswith("bn") else 0 for name in columns}
    latest = {name: {"date": s[-1][0], "value": round(s[-1][1], digits[name])} for name, s in columns.items()}
    if isinstance(now, dict):
        latest["binance_btc_now"] = {"time": _stamp(now["time"]), "value": round(float(now["openInterest"]))}
    return Datum("Binance, Bybit and OKX open interest", BINANCE_DATA_PAGE, {
        "note": note, "latest": latest,
        "change_pct": {name: change_pcts(s, (7, 30, 90)) for name, s in columns.items()},
        "summary": {name: summarize(s, digits[name]) for name, s in columns.items()},
        "series": table(columns, days, digits), "gaps": gaps})


# ── long/short and taker flow ────────────────────────────────────────────────

@source(ttl=HOURLY)
async def long_short() -> Datum:
    """How futures traders lean: the share of Binance accounts long (all accounts and the largest
    accounts), the largest accounts' share of positions long, the taker buy/sell ratio (30 days),
    and the share of OKX accounts long (180 days)."""
    params = {"symbol": SYMBOL, "period": "1d", "limit": 30}
    accounts, top_accounts, top_positions, taker, okx = await asyncio.gather(
        http.get_json(f"{FAPI}/futures/data/globalLongShortAccountRatio", params=params),
        http.get_json(f"{FAPI}/futures/data/topLongShortAccountRatio", params=params),
        http.get_json(f"{FAPI}/futures/data/topLongShortPositionRatio", params=params),
        http.get_json(f"{FAPI}/futures/data/takerlongshortRatio", params=params),
        _okx("/rubik/stat/contracts/long-short-account-ratio", {"ccy": "BTC", "period": "1D"}), return_exceptions=True)
    gaps: list[str] = []
    columns: dict[str, Series] = {}
    for name, rows, field, scale in (("accounts_long_pct", accounts, "longAccount", 100),
                                     ("top_accounts_long_pct", top_accounts, "longAccount", 100),
                                     ("top_positions_long_pct", top_positions, "longAccount", 100),
                                     ("taker_buy_sell_ratio", taker, "buySellRatio", 1)):
        if isinstance(rows, BaseException):
            gaps.append(f"Binance {name} unavailable: {rows}")
        else:
            columns[name] = sorted((utc_day(r["timestamp"]), float(r[field]) * scale) for r in rows)
    if isinstance(okx, BaseException):
        gaps.append(f"OKX long/short ratio unavailable: {okx}")
    else:       # OKX gives longs over shorts; the share long is ratio / (1 + ratio)
        columns["okx_accounts_long_pct"] = [(utc_day(r[0]), float(r[1]) / (1 + float(r[1])) * 100)
                                            for r in _okx_complete(okx)]
    columns = {k: v for k, v in columns.items() if v}
    if not columns:
        raise ExternalAPIError("no exchange returned long/short ratios")
    digits = {name: 3 if name == "taker_buy_sell_ratio" else 1 for name in columns}
    note = ("Accounts long: the share of Binance BTCUSDT futures accounts with a net long position, a head count, not "
            "money. Largest accounts: Binance's top 20% of accounts by margin; their position share weighs by position "
            "size. Taker ratio: aggressive buy volume over aggressive sell volume that day (above 1: buyers were "
            "paying the offer). Binance keeps 30 days; OKX's account ratio, turned into a long share, covers 180 days. "
            + OKX_DAY_NOTE)
    return Datum("Binance futures trading data, OKX rubik statistics", BINANCE_DATA_PAGE, {
        "note": note,
        "latest": {name: {"date": s[-1][0], "value": round(s[-1][1], digits[name])} for name, s in columns.items()},
        "summary": {name: summarize(s, digits[name]) for name, s in columns.items()},
        "series": table(columns, 180, digits), "gaps": gaps})


# ── options ──────────────────────────────────────────────────────────────────

@source(ttl=HOURLY)
async def options() -> Datum:
    """BTC options on OKX per day: the put/call ratio of open interest and of volume, and open
    interest and volume in BTC."""
    ratios, totals = await asyncio.gather(
        _okx("/rubik/stat/option/open-interest-volume-ratio", {"ccy": "BTC", "period": "1D"}),
        _okx("/rubik/stat/option/open-interest-volume", {"ccy": "BTC", "period": "1D"}))
    ratios, totals = _okx_complete(ratios), _okx_complete(totals)
    if not ratios:
        raise ExternalAPIError("OKX returned no option statistics")
    # OKX publishes calls over puts (checked against its per-option open interest on 2026-11-15): invert it.
    columns: dict[str, Series] = {
        "put_call_oi_ratio": [(utc_day(r[0]), 1 / float(r[1])) for r in ratios if float(r[1]) > 0],
        "put_call_volume_ratio": [(utc_day(r[0]), 1 / float(r[2])) for r in ratios if float(r[2]) > 0],
        "open_interest_btc": [(utc_day(r[0]), float(r[1])) for r in totals],
        "volume_btc": [(utc_day(r[0]), float(r[2])) for r in totals]}
    columns = {k: v for k, v in columns.items() if v}
    digits = {"put_call_oi_ratio": 3, "put_call_volume_ratio": 3, "open_interest_btc": 0, "volume_btc": 0}
    note = ("OKX options on BTC. Put/call ratio: open interest in puts over open interest in calls (above 1: more "
            "protection held than upside bets); the volume ratio does the same for the day's trading. Open interest and "
            "volume in BTC. OKX publishes calls over puts; Kirke inverts it. Complete days only. " + OKX_DAY_NOTE)
    return Datum("OKX rubik option statistics", "https://www.okx.com/trade-market/info/options", {
        "note": note,
        "latest": {name: {"date": s[-1][0], "value": round(s[-1][1], digits[name])} for name, s in columns.items()},
        "summary": {name: summarize(s, digits[name]) for name, s in columns.items()},
        "series": table(columns, 180, digits)})


# ── liquidations ─────────────────────────────────────────────────────────────

async def _okx_liquidation_orders(family: str, pages: int) -> dict[str, Any]:
    """One OKX perpetual's public liquidation orders, newest first, at most ``pages`` pages of 100.
    Contract sizes: BTC-USDT is 0.01 BTC a contract, BTC-USD is 100 USD a contract."""
    longs = shorts = 0.0
    stamps: list[int] = []
    after, reached_end = None, False
    for _ in range(pages):
        params: dict[str, Any] = {"instType": "SWAP", "instFamily": family, "state": "filled", "limit": 100}
        if after:
            params["after"] = after
        details = [x for group in await _okx("/public/liquidation-orders", params) for x in group.get("details") or []]
        if not details:
            reached_end = True
            break
        for x in details:
            size = float(x["sz"])
            value = size * 0.01 * float(x["bkPx"]) if family == "BTC-USDT" else size * 100.0
            if x.get("side") == "sell":          # a long closed by force sells
                longs += value
            else:
                shorts += value
        page = [int(x["ts"]) for x in details]
        stamps += page
        after = min(page)
    if not stamps:
        return {"orders": 0}
    return {"from": _stamp(min(stamps)), "to": _stamp(max(stamps)), "orders": len(stamps),
            "whole_feed_read": reached_end, "longs_usd_million": round(longs / 1e6, 2),
            "shorts_usd_million": round(shorts / 1e6, 2)}


async def _okx_recent_liquidations() -> dict[str, Any]:
    """What OKX's public feed shows for its BTC-USDT and BTC-USD perpetuals; the feed keeps about
    the last day, and a busy day of BTC-USDT orders is more than the pages read here."""
    usdt, usd = await asyncio.gather(_okx_liquidation_orders("BTC-USDT", 20), _okx_liquidation_orders("BTC-USD", 10))
    return {"BTC-USDT-SWAP": usdt, "BTC-USD-SWAP": usd}


def _gate_days(rows: list[dict[str, Any]]) -> dict[str, Series]:
    """Gate.io's 4-hour statistics summed into complete UTC days (six rows each; today is left out).
    Its own daily rows skip days, so they are not used."""
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0])
    for r in rows:
        day = sums[utc_day(r["time"])]
        day[0] += float(r.get("long_liq_usd") or 0)
        day[1] += float(r.get("short_liq_usd") or 0)
        day[2] += 1
    now = today().isoformat()
    done = [(d, v) for d, v in sorted(sums.items()) if d < now and v[2] == 6]
    return {"longs_usd_million": [(d, v[0] / 1e6) for d, v in done],
            "shorts_usd_million": [(d, v[1] / 1e6) for d, v in done]}


@source(ttl=HOURLY)
async def liquidations(days: int = 90) -> Datum:
    """Forced closes per day on Gate.io's BTC_USDT perpetual, longs and shorts in USD millions, and
    what OKX's public feed shows for about the last day."""
    days = span(days, 160)
    stats, recent = await asyncio.gather(
        http.get_json(f"{GATE}/contract_stats", params={"contract": "BTC_USDT", "interval": "4h",
                                                        "limit": 6 * (days + 2)}),
        _okx_recent_liquidations(), return_exceptions=True)
    if isinstance(stats, BaseException) and isinstance(recent, BaseException):
        raise ExternalAPIError(f"no liquidation feed answered: Gate.io {stats}; OKX {recent}")
    gaps: list[str] = []
    columns: dict[str, Series] = {}
    if isinstance(stats, BaseException):
        gaps.append(f"Gate.io liquidations unavailable: {stats}")
    else:
        columns = _gate_days(stats)
    if isinstance(recent, BaseException):
        gaps.append(f"OKX liquidation orders unavailable: {recent}")
        recent = None
    note = ("Liquidations: positions closed by force because their margin ran out. A long closed by force sells, a short "
            "bought back by force buys. Daily totals are Gate.io's BTC_USDT perpetual only, summed from its 4-hour "
            "statistics: one venue, a sample of the market, not its total; read them as a gauge of which side was hurt. "
            "OKX's public feed keeps only about the last day; okx_recent sums the orders read for each perpetual and the "
            "hours they cover (whole_feed_read false: the page limit cut the older hours).")
    data: dict[str, Any] = {"note": note, "okx_recent": recent, "gaps": gaps}
    if columns and columns["longs_usd_million"]:
        longs, shorts = columns["longs_usd_million"], columns["shorts_usd_million"]

        def window(n: int) -> dict[str, float]:
            return {"longs_usd_million": round(sum(v for _, v in longs[-n:]), 2),
                    "shorts_usd_million": round(sum(v for _, v in shorts[-n:]), 2)}

        top_long, top_short = max(longs, key=lambda p: p[1]), max(shorts, key=lambda p: p[1])
        data |= {"latest": {"date": longs[-1][0], "longs_usd_million": round(longs[-1][1], 2),
                            "shorts_usd_million": round(shorts[-1][1], 2)},
                 "sums": {"7_days": window(7), "30_days": window(30)},
                 "largest_day_for_longs": {"date": top_long[0], "usd_million": round(top_long[1], 2)},
                 "largest_day_for_shorts": {"date": top_short[0], "usd_million": round(top_short[1], 2)},
                 "summary": {name: summarize(s, 2) for name, s in columns.items()},
                 "series": table(columns, days, dict.fromkeys(columns, 2))}
    return Datum("Gate.io contract statistics (4-hour, summed by day), OKX liquidation orders (last day)",
                 "https://www.gate.io/futures-data/BTC_USDT", data)
