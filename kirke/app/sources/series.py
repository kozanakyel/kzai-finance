"""Arithmetic over daily series, the same for every source. A model never does this.

A series is a list of ``(YYYY-MM-DD, value)`` pairs, oldest first. Sources put
``{"summary": summarize(s), "series": points(s)}`` in their data: the summary gives an agent the
latest value with its yardsticks (a week, a month, a quarter ago, the range, the percentile, the
last time it was this high or low); the series feeds the charts (an agent sees only its tail).
"""
from __future__ import annotations

import bisect
from datetime import date, timedelta
from typing import Any

Series = list[tuple[str, float]]


def clean(series: Series) -> Series:
    return sorted(((d, float(v)) for d, v in series if v is not None), key=lambda p: p[0])


def points(series: Series, digits: int = 4) -> list[dict[str, Any]]:
    return [{"date": d, "value": round(v, digits)} for d, v in series]


def tail(series: Series, n: int, digits: int = 2) -> list[dict[str, Any]]:
    return [{"date": d, "value": round(v, digits)} for d, v in series[-n:]]


def rolling_sum(series: Series, n: int) -> Series:
    return [(series[i][0], sum(v for _, v in series[i - n + 1: i + 1])) for i in range(n - 1, len(series))]


def rolling_mean(series: Series, n: int) -> Series:
    return [(d, v / n) for d, v in rolling_sum(series, n)]


def diff(series: Series, n: int) -> Series:
    return [(series[i][0], series[i][1] - series[i - n][1]) for i in range(n, len(series))]


def between(series: Series, start: date | str, end: date | str) -> Series:
    return [(d, v) for d, v in series if str(start) <= d <= str(end)]


def change(series: Series, start: date | str, end: date | str) -> dict[str, Any] | None:
    """The change from the first point on or after ``start`` to the last on or before ``end``."""
    inside = between(series, start, end)
    if len(inside) < 2:
        return None
    (d0, a), (d1, b) = inside[0], inside[-1]
    return {"from": d0, "to": d1, "start": round(a, 4), "end": round(b, 4), "change": round(b - a, 4),
            "change_pct": round((b / a - 1) * 100, 2) if a else None}


def summarize(series: Series, digits: int = 2, window_days: int = 730) -> dict[str, Any]:
    """The latest value with its yardsticks: a week, a month and a quarter before, the range over
    ``window_days``, where the latest sits in that range, and when it was last this low or high."""
    s = clean(series)
    if not s:
        return {"latest": None}
    d0, v0 = s[-1]
    dates = [d for d, _ in s]

    def ago(n: int) -> dict[str, Any] | None:
        target = (date.fromisoformat(d0) - timedelta(days=n)).isoformat()
        i = bisect.bisect_right(dates, target) - 1
        return {"date": s[i][0], "value": round(s[i][1], digits)} if i >= 0 else None

    start = (date.fromisoformat(d0) - timedelta(days=window_days)).isoformat()
    window = [(d, v) for d, v in s if d >= start]
    low, high = min(window, key=lambda p: p[1]), max(window, key=lambda p: p[1])
    return {
        "latest": {"date": d0, "value": round(v0, digits)},
        "a_week_before": ago(7), "a_month_before": ago(30), "a_quarter_before": ago(90),
        "window": f"{window[0][0]} to {d0}",
        "window_low": {"date": low[0], "value": round(low[1], digits)},
        "window_high": {"date": high[0], "value": round(high[1], digits)},
        "percentile_in_window": round(sum(1 for _, v in window if v <= v0) / len(window) * 100, 1),
        "last_earlier_day_this_low_or_lower": next((d for d, v in reversed(s[:-1]) if v <= v0), None),
        "last_earlier_day_this_high_or_higher": next((d for d, v in reversed(s[:-1]) if v >= v0), None),
        "first_day_of_series": s[0][0],
    }


def streak(series: Series, negative: bool = True) -> int:
    """How many of the latest points in a row are below zero (or above, with ``negative=False``)."""
    n = 0
    for _, v in reversed(series):
        if (v < 0) if negative else (v > 0):
            n += 1
        else:
            break
    return n
