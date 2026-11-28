"""Bitcoin on chain: what coins cost their holders, coins moving onto and off exchanges, network
activity, mining and fees.

CoinMetrics' community API (free, no key) gives the daily metrics, all of them in one call per run;
mempool.space gives fees, the mempool and the next difficulty adjustment as they stand now;
bitcoin-data.com gives the short-term holders' cost basis, which its free tier publishes about seven
days late. Each source returns compact data: yardsticks per figure under ``summary`` and one
``series`` of daily rows (an agent reads its tail, a chart draws it whole).

The small helpers at the top (``table``, ``span``, ``bgeometrics``) are shared by the other market
source modules (``ethereum``, ``flows``, ``derivatives``).
"""
from __future__ import annotations

import asyncio
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.evidence.log import Datum
from app.infra import http
from app.sources import prices
from app.sources.cache import DAILY, source
from app.sources.series import Series, rolling_mean, rolling_sum, summarize
from app.shared.clock import today
from app.shared.errors import ExternalAPIError

COINMETRICS = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
COINMETRICS_PAGE = "https://charts.coinmetrics.io/network-data/"
METRICS = ("PriceUSD", "CapMVRVCur", "AdrActCnt", "TxCnt", "FlowInExNtv", "FlowOutExNtv", "SplyExNtv",
           "FeeTotNtv", "IssTotNtv", "HashRate")
MEMPOOL = "https://mempool.space/api"
BGEOMETRICS = "https://bitcoin-data.com"
BGEOMETRICS_PAGE = "https://charts.bgeometrics.com/"
HISTORY_DAYS = 800      # fetched, so two-year yardsticks and 30-day sums have their history
MAX_DAYS = 400          # the longest series a source hands out


# ── shared helpers ───────────────────────────────────────────────────────────

def span(days: int, longest: int = MAX_DAYS) -> int:
    """A series length a source will hand out: at least a week, at most ``longest`` days."""
    return max(7, min(int(days), longest))


def table(columns: dict[str, Series], days: int, digits: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Several daily series as rows ``{"date": ..., name: value}``, oldest first, over the last
    ``days`` days up to the newest date any of them has. A series without that day gives None."""
    digits = digits or {}
    maps = {name: dict(s) for name, s in columns.items()}
    dates = sorted({d for s in columns.values() for d, _ in s})
    if not dates:
        return []
    first = (date.fromisoformat(dates[-1]) - timedelta(days=days - 1)).isoformat()
    return [{"date": d, **{name: (round(m[d], digits.get(name, 2)) if d in m else None) for name, m in maps.items()}}
            for d in dates if d >= first]


def value_on(series: Series, day: str) -> float | None:
    """The value on ``day`` or the last one before it."""
    earlier = [v for d, v in series if d <= day]
    return earlier[-1] if earlier else None


def days_before(day: str, n: int) -> str:
    return (date.fromisoformat(day) - timedelta(days=n)).isoformat()


def pct(a: float | None, b: float | None, digits: int = 2) -> float | None:
    """How far ``a`` is above ``b``, in percent."""
    return round((a / b - 1) * 100, digits) if a is not None and b else None


def utc_day(stamp: int | float | str) -> str:
    """A Unix time in seconds or milliseconds as its UTC date."""
    value = float(stamp)
    if value > 1e11:
        value /= 1000
    return datetime.fromtimestamp(value, tz=timezone.utc).date().isoformat()


_LOCKS: dict[str, tuple[asyncio.AbstractEventLoop, asyncio.Lock]] = {}


def loop_lock(key: str) -> asyncio.Lock:
    """One lock per key and event loop (a lock is tied to the loop that first waits on it)."""
    loop = asyncio.get_running_loop()
    held = _LOCKS.get(key)
    if held is None or held[0] is not loop:
        held = _LOCKS[key] = (loop, asyncio.Lock())
    return held[1]


_KEPT: dict[str, tuple[float, Any]] = {}
_REFUSED: dict[str, tuple[float, str]] = {}
KEEP_S = 3600.0
REFUSED_S = 900.0


async def bgeometrics(path: str) -> list[dict[str, Any]]:
    """A bitcoin-data.com (BGeometrics) series, oldest first. Its free tier allows 10 calls an hour
    and 15 a day per IP, so an answer is also kept in this process for an hour (every run, chart and
    test in one process shares one call) and a refusal for a quarter of an hour (nobody asks again
    in vain). A connection that fails is tried once more."""
    async with loop_lock(f"bgeometrics:{path}"):
        kept, refused = _KEPT.get(path), _REFUSED.get(path)
        if kept and time.monotonic() - kept[0] < KEEP_S:
            return kept[1]
        if refused and time.monotonic() - refused[0] < REFUSED_S:
            raise ExternalAPIError(refused[1])
        for attempt in (1, 2):
            try:
                rows = await http.get_json(f"{BGEOMETRICS}{path}", timeout_s=60.0)
                break
            except ExternalAPIError as exc:
                if "HTTP 429" in str(exc):
                    message = (f"bitcoin-data.com refused {path}: its free tier allows 10 calls an hour and 15 a day "
                               "per IP, and they are used up")
                    _REFUSED[path] = (time.monotonic(), message)
                    raise ExternalAPIError(message) from exc
                if attempt == 2 or not isinstance(exc.__cause__, httpx.TransportError):
                    raise
                await asyncio.sleep(2.0)
        if not isinstance(rows, list) or not rows:
            raise ExternalAPIError(f"bitcoin-data.com returned no rows for {path}")
        _KEPT[path] = (time.monotonic(), rows)
        return rows


def column(rows: list[dict[str, Any]], metric: str) -> Series:
    """One CoinMetrics metric as a daily series."""
    return [(r["time"][:10], float(r[metric])) for r in rows if r.get(metric) not in (None, "")]


# ── CoinMetrics, once per run ────────────────────────────────────────────────

@source()
async def coinmetrics_daily() -> Datum:
    """Every daily CoinMetrics metric the on-chain sources read, over the last 800 days, in one call.
    Made once per run and shared by the sources below; the sources themselves are cached daily."""
    start = (today() - timedelta(days=HISTORY_DAYS)).isoformat()
    url: str | None = COINMETRICS
    params: dict | None = {"assets": "btc", "metrics": ",".join(METRICS), "frequency": "1d", "start_time": start,
                           "page_size": 10000}
    rows: list[dict[str, Any]] = []
    for _ in range(5):
        answer = await http.get_json(url, params=params, timeout_s=60.0)
        rows += [{k: r[k] for k in ("time", *METRICS) if k in r} for r in answer.get("data") or []]
        url, params = answer.get("next_page_url"), None
        if not url:
            break
    if not rows:
        raise ExternalAPIError("CoinMetrics returned no rows")
    return Datum("CoinMetrics community API", COINMETRICS_PAGE, {"rows": rows})


# ── the four on-chain sources ────────────────────────────────────────────────

COST_NOTE = ("Realized price = price / MVRV: the average price at which every coin last moved, so the average "
             "holder's cost. MVRV below 1 means the average holder is at a loss. The short-term holders' cost is "
             "the average cost of coins that last moved within 155 days; bitcoin-data.com's free feed of it runs "
             "about seven days behind. The 200-week average is the mean of the last 200 weekly closes on Binance.")


@source(ttl=DAILY)
async def cost_basis(days: int = 400) -> Datum:
    """BTC price against what coins cost their holders: the realized price (price / MVRV), the
    short-term holders' cost (about seven days late) and the 200-week average of weekly closes."""
    days = span(days)
    cm, sth_rows, weeks = await asyncio.gather(coinmetrics_daily(), bgeometrics("/v1/sth-realized-price"),
                                               prices.fetch_candles("BTC", "1w", 400), return_exceptions=True)
    if isinstance(cm, BaseException):
        raise cm
    gaps: list[str] = []
    rows = cm.data["rows"]
    price, mvrv = column(rows, "PriceUSD"), column(rows, "CapMVRVCur")
    prices_by_day = dict(price)
    realized = [(d, prices_by_day[d] / m) for d, m in mvrv if d in prices_by_day and m]
    if not price or not realized:
        raise ExternalAPIError("CoinMetrics returned no price or MVRV")

    sth: Series = []
    if isinstance(sth_rows, BaseException):
        gaps.append(f"short-term holders' cost unavailable: {sth_rows}")
    else:
        sth = sorted((r["d"], float(r["sthRealizedPrice"])) for r in sth_rows
                     if r.get("d") and r.get("sthRealizedPrice") not in (None, ""))

    sma: Series = []
    if isinstance(weeks, BaseException):
        gaps.append(f"200-week average unavailable: {weeks}")
    else:
        closes = [c["close"] for c in weeks]
        weekly = [(weeks[i]["time"][:10], sum(closes[i - 199: i + 1]) / 200) for i in range(199, len(weeks))]
        sma = [(d, value_on(weekly, d)) for d, _ in price if weekly and d >= weekly[0][0]]

    d0, p0 = price[-1]
    r0, m0 = dict(realized).get(d0), dict(mvrv).get(d0)
    latest: dict[str, Any] = {"date": d0, "price_usd": round(p0), "realized_price_usd": round(r0) if r0 else None,
                              "mvrv": round(m0, 3) if m0 else None, "price_above_realized_price_pct": pct(p0, r0)}
    if sma:
        latest |= {"sma_200w_usd": round(sma[-1][1]), "price_above_sma_200w_pct": pct(p0, sma[-1][1])}
    sth_block = None
    if sth:
        ds, vs = sth[-1]
        sth_block = {"date": ds, "value_usd": round(vs),
                     "days_behind_price": (date.fromisoformat(d0) - date.fromisoformat(ds)).days,
                     "price_that_day_usd": round(prices_by_day[ds]) if ds in prices_by_day else None,
                     "price_above_it_that_day_pct": pct(prices_by_day.get(ds), vs),
                     "latest_price_above_it_pct": pct(p0, vs)}
    summary = {"price_usd": summarize(price, 0), "realized_price_usd": summarize(realized, 0), "mvrv": summarize(mvrv, 3)}
    if sth:
        summary["short_term_holder_cost_usd"] = summarize(sth, 0)
    series = table({"price_usd": price, "realized_price_usd": realized, "mvrv": mvrv, "sth_cost_usd": sth,
                    "sma_200w_usd": sma}, days, {"price_usd": 0, "realized_price_usd": 0, "mvrv": 3, "sth_cost_usd": 0,
                                                 "sma_200w_usd": 0})
    source_name = ("CoinMetrics community API (price, MVRV), bitcoin-data.com (short-term holders' cost), "
                   "Binance (weekly closes)")
    return Datum(source_name, COINMETRICS_PAGE, {"note": COST_NOTE, "latest": latest, "short_term_holder_cost": sth_block,
                                                  "summary": summary, "series": series, "gaps": gaps})


@source(ttl=DAILY)
async def exchange_flows(days: int = 400) -> Datum:
    """BTC sent to and from exchange wallets each day, the net of the two and the balance exchanges hold."""
    days = span(days)
    rows = (await coinmetrics_daily()).data["rows"]
    inflow, outflow, balance = column(rows, "FlowInExNtv"), column(rows, "FlowOutExNtv"), column(rows, "SplyExNtv")
    out_by_day = dict(outflow)
    net = [(d, v - out_by_day[d]) for d, v in inflow if d in out_by_day]
    if not net or not balance:
        raise ExternalAPIError("CoinMetrics returned no exchange flows")
    net7, net30 = rolling_sum(net, 7), rolling_sum(net, 30)
    d0, b0 = balance[-1]
    n0 = net[-1]
    latest = {"date": n0[0], "inflow_btc": round(dict(inflow)[n0[0]]), "outflow_btc": round(out_by_day[n0[0]]),
              "net_btc": round(n0[1]), "balance_date": d0, "balance_btc": round(b0)}
    before = {n: value_on(balance, days_before(d0, n)) for n in (7, 30, 90)}
    change = {f"{n}_days": round(b0 - v) if v is not None else None for n, v in before.items()}
    note = ("Coins sent to and from wallets CoinMetrics labels as exchange wallets, in BTC. Net = inflow minus outflow: "
            "positive means more coins arrived on exchanges than left (supply that may be sold), negative means coins "
            "left for private wallets. Flows and balance are built from different sets of labelled addresses and can "
            "disagree; the latest days are preliminary and may be revised.")
    return Datum("CoinMetrics community API", COINMETRICS_PAGE, {
        "note": note, "latest": latest, "balance_change_btc": change,
        "summary": {"net_btc_7d_sum": summarize(net7, 0), "net_btc_30d_sum": summarize(net30, 0),
                    "balance_btc": summarize(balance, 0)},
        "series": table({"inflow_btc": inflow, "outflow_btc": outflow, "net_btc": net, "net_btc_7d_sum": net7,
                         "balance_btc": balance}, days, dict.fromkeys(("inflow_btc", "outflow_btc", "net_btc",
                                                                       "net_btc_7d_sum", "balance_btc"), 0))})


@source(ttl=DAILY)
async def network_activity(days: int = 400) -> Datum:
    """Active addresses and transactions per day, with their 7-day averages."""
    days = span(days)
    rows = (await coinmetrics_daily()).data["rows"]
    active, txs = column(rows, "AdrActCnt"), column(rows, "TxCnt")
    if not active or not txs:
        raise ExternalAPIError("CoinMetrics returned no activity data")
    active7, txs7 = rolling_mean(active, 7), rolling_mean(txs, 7)
    note = ("Active addresses: distinct addresses that sent or received bitcoin that day. Transactions: on-chain "
            "transactions that day. Read the 7-day averages: weekends are quieter.")
    return Datum("CoinMetrics community API", COINMETRICS_PAGE, {
        "note": note,
        "latest": {"date": active[-1][0], "active_addresses": round(active[-1][1]), "transactions": round(txs[-1][1]),
                   "active_addresses_7d_avg": round(active7[-1][1]), "transactions_7d_avg": round(txs7[-1][1])},
        "summary": {"active_addresses_7d_avg": summarize(active7, 0), "transactions_7d_avg": summarize(txs7, 0)},
        "series": table({"active_addresses": active, "active_addresses_7d_avg": active7, "transactions": txs,
                         "transactions_7d_avg": txs7}, days, dict.fromkeys(("active_addresses", "active_addresses_7d_avg",
                                                                             "transactions", "transactions_7d_avg"), 0))})


def _mempool_now(fees: Any, pool: Any, adjustment: Any, gaps: list[str]) -> dict[str, Any]:
    now: dict[str, Any] = {}
    if isinstance(fees, dict):
        now["fees_sat_per_vbyte"] = {"next_block": fees.get("fastestFee"), "half_hour": fees.get("halfHourFee"),
                                     "hour": fees.get("hourFee"), "economy": fees.get("economyFee"),
                                     "minimum": fees.get("minimumFee")}
    else:
        gaps.append(f"mempool.space fees unavailable: {fees}")
    if isinstance(pool, dict):
        now["mempool"] = {"transactions": pool.get("count"), "vsize_mvb": round((pool.get("vsize") or 0) / 1e6, 1),
                          "fees_waiting_btc": round((pool.get("total_fee") or 0) / 1e8, 3)}
    else:
        gaps.append(f"mempool.space mempool unavailable: {pool}")
    if isinstance(adjustment, dict):
        when = adjustment.get("estimatedRetargetDate")
        now["difficulty_adjustment"] = {
            "progress_pct": round(adjustment.get("progressPercent") or 0, 1),
            "estimated_change_pct": round(adjustment.get("difficultyChange") or 0, 2),
            "estimated_date": utc_day(when) if when else None, "blocks_to_go": adjustment.get("remainingBlocks"),
            "previous_change_pct": round(adjustment.get("previousRetarget") or 0, 2)}
    else:
        gaps.append(f"mempool.space difficulty adjustment unavailable: {adjustment}")
    return now


@source(ttl=DAILY)
async def mining_and_fees(days: int = 400) -> Datum:
    """Hash rate, fees paid to miners and their share of miner revenue per day (CoinMetrics), and
    fees, the mempool and the next difficulty adjustment as they stand now (mempool.space)."""
    days = span(days)
    cm, fees, pool, adjustment = await asyncio.gather(
        coinmetrics_daily(), http.get_json(f"{MEMPOOL}/v1/fees/recommended"), http.get_json(f"{MEMPOOL}/mempool"),
        http.get_json(f"{MEMPOOL}/v1/difficulty-adjustment"), return_exceptions=True)
    if isinstance(cm, BaseException):
        raise cm
    rows = cm.data["rows"]
    hashrate = [(d, v / 1e6) for d, v in column(rows, "HashRate")]          # TH/s -> EH/s
    fee_btc, issued = column(rows, "FeeTotNtv"), dict(column(rows, "IssTotNtv"))
    share = [(d, f / (f + issued[d]) * 100) for d, f in fee_btc if d in issued and f + issued[d] > 0]
    if not hashrate or not fee_btc:
        raise ExternalAPIError("CoinMetrics returned no mining data")
    hash7, fee7, share7 = rolling_mean(hashrate, 7), rolling_mean(fee_btc, 7), rolling_mean(share, 7)
    gaps: list[str] = []
    note = ("Hash rate in EH/s, estimated from how fast blocks came, so daily values are noisy: read the 7-day average. "
            "Fees: BTC paid to miners in transaction fees that day; fee share: fees as a part of miner revenue "
            "(fees plus new coins). 'now' is mempool.space at the time of the call.")
    return Datum("CoinMetrics community API, mempool.space", "https://mempool.space/mining", {
        "note": note, "now": _mempool_now(fees, pool, adjustment, gaps),
        "latest": {"date": hashrate[-1][0], "hash_rate_ehs": round(hashrate[-1][1]),
                   "hash_rate_ehs_7d_avg": round(hash7[-1][1]),
                   "fees_btc": round(fee_btc[-1][1], 3), "fees_btc_7d_avg": round(fee7[-1][1], 3),
                   "fee_share_pct": round(share[-1][1], 2) if share else None,
                   "new_coins_btc": round(issued.get(fee_btc[-1][0], 0), 3)},
        "summary": {"hash_rate_ehs_7d_avg": summarize(hash7, 0), "fees_btc_7d_avg": summarize(fee7, 3),
                    "fee_share_7d_avg_pct": summarize(share7, 2)},
        "series": table({"hash_rate_ehs": hashrate, "hash_rate_ehs_7d_avg": hash7, "fees_btc": fee_btc,
                         "fee_share_pct": share}, days,
                        {"hash_rate_ehs": 0, "hash_rate_ehs_7d_avg": 0, "fees_btc": 3, "fee_share_pct": 2}),
        "gaps": gaps})
