"""Indicator arithmetic over a list of closes. Pure functions; a model never does this."""
from __future__ import annotations

import math


def _round(value: float) -> float:
    return round(value, 4)


def sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return _round(sum(values[-period:]) / period)


def ema(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    current = sum(values[:period]) / period
    for value in values[period:]:
        current = value * k + current * (1 - k)
    return _round(current)


def rsi(values: list[float], period: int = 14) -> float | None:
    """Wilder's RSI."""
    if len(values) <= period:
        return None
    gain = loss = 0.0
    for i in range(1, period + 1):
        change = values[i] - values[i - 1]
        if change >= 0:
            gain += change
        else:
            loss -= change
    gain /= period
    loss /= period
    for i in range(period + 1, len(values)):
        change = values[i] - values[i - 1]
        gain = (gain * (period - 1) + max(change, 0.0)) / period
        loss = (loss * (period - 1) + max(-change, 0.0)) / period
    if loss == 0:
        return 50.0 if gain == 0 else 100.0
    return _round(100 - 100 / (1 + gain / loss))


def percent_change(values: list[float], periods_back: int) -> float | None:
    if len(values) <= periods_back:
        return None
    last, previous = values[-1], values[-1 - periods_back]
    if previous == 0:
        return None
    return _round((last - previous) / previous * 100)


def realized_volatility(values: list[float], periods: int = 30) -> float | None:
    """The standard deviation of the last ``periods`` close-to-close moves, in percent per period
    (daily closes: percent per day)."""
    if len(values) <= periods:
        return None
    window = values[-periods - 1:]
    moves = [(b / a - 1) * 100 for a, b in zip(window, window[1:]) if a]
    if len(moves) < 2:
        return None
    mean = sum(moves) / len(moves)
    return _round(math.sqrt(sum((m - mean) ** 2 for m in moves) / (len(moves) - 1)))
