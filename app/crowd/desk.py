"""Desk pages (E): what a person keeps on their own desk beside the paper.

The paper is one for everyone, so 34 of 38 people ended up saying the same thing in the same
words (2026-11-27 research). A desk page is a small block of facts computed in code from the
data up to the day being decided, different by kind of person:

- ``cycle``: where the coin stands in its long cycle: the all-time high, how far below it, the
  past falls of more than half from a peak and how deep they went, the 200-day average, the year.
- ``trend``: the 50- and 200-day averages, the last eight weekly closes, how much it moves.
- ``derivatives``: perpetual futures funding over the last week and the change in open interest.

Nothing here is written by a model. A source that does not answer gives a null field, never a
guess. A replay sees only data up to the replayed day.
"""
from __future__ import annotations

import asyncio
import logging
import math
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

import httpx

from app.people.models import Persona

logger = logging.getLogger(__name__)

DESK_KINDS = ("cycle", "trend", "derivatives")
_HISTORY: dict[str, Any] = {}          # yahoo ticker -> daily closes (one fetch per process)
BINANCE_FAPI = "https://fapi.binance.com"


def desk_for(persona: Persona, desks: dict[str, dict]) -> dict | None:
    kind = (persona.traits or {}).get("desk")
    return desks.get(kind) if kind else None


async def load_desks(asset, day: date, people: list[Persona], warnings: list[str]) -> dict[str, dict]:
    kinds = {(p.traits or {}).get("desk") for p in people} & set(DESK_KINDS)
    if not kinds:
        return {}
    desks: dict[str, dict] = {}
    closes = None
    if kinds & {"cycle", "trend"}:
        try:
            closes = await asyncio.to_thread(_daily_closes, asset.yahoo_ticker)
            closes = [(d, c) for d, c in closes if d <= day]
        except Exception as exc:  # noqa: BLE001 - a desk without its history stays empty
            warnings.append(f"Desk price history unavailable: {exc!r}")
    if "cycle" in kinds:
        desks["cycle"] = cycle_page(closes) if closes else None
    if "trend" in kinds:
        desks["trend"] = trend_page(closes) if closes else None
    if "derivatives" in kinds:
        desks["derivatives"] = await derivatives_page(asset.symbol, day, warnings)
    return {k: v for k, v in desks.items() if v}


def _daily_closes(ticker: str) -> list[tuple[date, float]]:
    if ticker not in _HISTORY:
        import yfinance as yf

        frame = yf.Ticker(ticker).history(period="max", interval="1d", auto_adjust=False)
        _HISTORY[ticker] = [(ts.date(), float(c)) for ts, c in zip(frame.index, frame["Close"]) if c == c]
    return _HISTORY[ticker]


def _avg(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _pct(a: float | None, b: float | None) -> float | None:
    return round(100.0 * (a / b - 1.0), 1) if a and b else None


def past_falls(closes: list[tuple[date, float]], min_depth_pct: float = 50.0) -> list[dict]:
    """Every completed fall of more than ``min_depth_pct`` from a record high to the lowest close
    before the next record: peak date and price, low date and price, depth, days from peak to low,
    and days from the low until the old record was taken back."""
    falls: list[dict] = []
    peak_d, peak = closes[0]
    low_d, low = peak_d, peak
    for d, c in closes[1:]:
        if c > peak:
            depth = 100.0 * (1.0 - low / peak)
            # The first close of the history is not a record anyone saw, only where the data starts.
            if depth >= min_depth_pct and peak_d != closes[0][0]:
                falls.append({
                    "peak_date": peak_d.isoformat(), "peak": round(peak), "low_date": low_d.isoformat(),
                    "low": round(low), "fall_pct": -round(depth, 1),
                    "days_peak_to_low": (low_d - peak_d).days, "days_low_to_new_record": (d - low_d).days,
                })
            peak_d, peak, low_d, low = d, c, d, c
        elif c < low:
            low_d, low = d, c
    return falls


def cycle_page(closes: list[tuple[date, float]]) -> dict | None:
    if len(closes) < 400:
        return None
    today_d, price = closes[-1]
    ath_d, ath = max(closes, key=lambda x: x[1])
    year = [c for _, c in closes[-365:]]
    since_ath = [c for d, c in closes if d >= ath_d]
    return {
        "as_of": today_d.isoformat(),
        "close": round(price),
        "all_time_high": round(ath),
        "all_time_high_date": ath_d.isoformat(),
        "below_all_time_high_pct": _pct(price, ath),
        "days_since_all_time_high": (today_d - ath_d).days,
        "lowest_close_since_high": round(min(since_ath)),
        "avg_200d": round(_avg([c for _, c in closes[-200:]])),
        "vs_avg_200d_pct": _pct(price, _avg([c for _, c in closes[-200:]])),
        "change_365d_pct": _pct(price, closes[-366][1]) if len(closes) > 366 else None,
        "low_365d": round(min(year)),
        "high_365d": round(max(year)),
        "past_falls_over_half": past_falls(closes[:-1]),
    }


def trend_page(closes: list[tuple[date, float]]) -> dict | None:
    if len(closes) < 220:
        return None
    today_d, price = closes[-1]
    a50, a200 = _avg([c for _, c in closes[-50:]]), _avg([c for _, c in closes[-200:]])
    a50_before = _avg([c for _, c in closes[-60:-10]])
    weekly = [closes[-1 - 7 * i] for i in range(8)][::-1]
    rets = [math.log(closes[i][1] / closes[i - 1][1]) for i in range(len(closes) - 365, len(closes))]

    def vol(xs: list[float]) -> float:
        m = sum(xs) / len(xs)
        return round(100.0 * math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) * math.sqrt(365), 1)

    return {
        "as_of": today_d.isoformat(),
        "close": round(price),
        "avg_50d": round(a50),
        "avg_200d": round(a200),
        "vs_avg_50d_pct": _pct(price, a50),
        "vs_avg_200d_pct": _pct(price, a200),
        "avg_50d_vs_avg_200d_pct": _pct(a50, a200),
        "avg_50d_ten_days_ago": round(a50_before),
        "weekly_closes": [{"date": d.isoformat(), "close": round(c)} for d, c in weekly],
        "weeks_down_of_last_8": sum(1 for i in range(1, len(weekly)) if weekly[i][1] < weekly[i - 1][1]),
        "volatility_30d_annual_pct": vol(rets[-30:]),
        "volatility_365d_annual_pct": vol(rets),
    }


async def derivatives_page(symbol: str, day: date, warnings: list[str]) -> dict | None:
    """Binance USD-M perpetual: funding over the 7 days up to the day's close, and open interest."""
    end = datetime.combine(day + timedelta(days=1), time(0), tzinfo=timezone.utc)
    end_ms = int(end.timestamp() * 1000) - 1
    start_ms = int((end - timedelta(days=7)).timestamp() * 1000)
    page: dict[str, Any] = {"as_of": day.isoformat(), "market": f"{symbol} perpetual futures"}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f"{BINANCE_FAPI}/fapi/v1/fundingRate",
                                 params={"symbol": symbol, "startTime": start_ms, "endTime": end_ms, "limit": 100})
            r.raise_for_status()
            rates = [float(x["fundingRate"]) * 100.0 for x in r.json()]
            if rates:
                page["funding_rate_last_pct"] = round(rates[-1], 4)
                page["funding_rate_avg_7d_pct"] = round(sum(rates) / len(rates), 4)
                page["funding_negative_of_last_7d"] = f"{sum(1 for x in rates if x < 0)} of {len(rates)} payments"
                page["funding_note"] = "paid every 8 hours; positive = longs pay shorts, negative = shorts pay longs"
            r = await client.get(f"{BINANCE_FAPI}/futures/data/openInterestHist",
                                 params={"symbol": symbol, "period": "1d", "limit": 30, "endTime": end_ms})
            if r.status_code == 200 and r.json():
                rows = sorted(r.json(), key=lambda x: x["timestamp"])
                rows = [x for x in rows if x["timestamp"] <= end_ms]
                if len(rows) >= 8:
                    now_oi, week_oi = float(rows[-1]["sumOpenInterestValue"]), float(rows[-8]["sumOpenInterestValue"])
                    page["open_interest_usd"] = round(now_oi)
                    page["open_interest_change_7d_pct"] = _pct(now_oi, week_oi)
    except Exception as exc:  # noqa: BLE001 - a desk page without its source is left out, not guessed
        warnings.append(f"Derivatives desk unavailable: {exc!r}")
        return None
    return page if len(page) > 2 else None


__all__ = ["DESK_KINDS", "cycle_page", "derivatives_page", "desk_for", "load_desks", "past_falls", "trend_page"]
