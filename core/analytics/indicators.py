"""Price indicators — pure stdlib, no third-party dependencies.

The Wilder RSI implementation here is the single source of truth. It was moved
out of ``infra/reporting/chart_builder.py`` so that both the report charts and
the simulation context (``SimulationContext.rsi``) read the same numbers.
``ChartBuilder._compute_rsi`` now delegates to ``rsi_series``.
"""
from __future__ import annotations

DEFAULT_RSI_PERIOD = 14


def rsi_series(closes: list[float], period: int = DEFAULT_RSI_PERIOD) -> list[float | None]:
    """Relative Strength Index via Wilder's smoothing method.

    Returns a list the same length as ``closes``; the first ``period`` entries
    are ``None`` because RSI is undefined before the first full window.
    An all-gains window yields 100.0 (zero average loss).
    """
    result: list[float | None] = [None] * len(closes)
    if len(closes) < period + 1:
        return result

    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(closes)):
        delta = closes[i] - closes[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(closes)):
        if avg_loss == 0.0:
            result[i] = 100.0
        else:
            rs = avg_gain / avg_loss
            result[i] = 100.0 - (100.0 / (1.0 + rs))
        idx = i - 1
        if idx < len(gains):
            avg_gain = (avg_gain * (period - 1) + gains[idx]) / period
            avg_loss = (avg_loss * (period - 1) + losses[idx]) / period
    return result


def latest_rsi(closes: list[float], period: int = DEFAULT_RSI_PERIOD) -> float | None:
    """Most recent defined RSI value, or None when the series is too short."""
    for value in reversed(rsi_series(closes, period)):
        if value is not None:
            return value
    return None
