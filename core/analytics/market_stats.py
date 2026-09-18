"""Regime statistics for a lookback window of closes — pure ``math``, nullable.

Moved out of the retired six-archetype chain (plan 016 stage 2); the crowd chain
uses ``vol_regime`` to tell the personas which volatility regime they are in.

``realized_vol_pct`` is the close-to-close daily sigma of log returns over the
whole window, in percent. It is a different number from a single bar's intraday
range, so callers must say which one they mean.
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from core.analytics.stylized_facts import excess_kurtosis, log_returns, std_return

MIN_CLOSES_FOR_STATS = 5
LOW_VOL_THRESHOLD_PCT = 1.5
HIGH_VOL_THRESHOLD_PCT = 4.0


class MarketStats(BaseModel):
    """Window statistics; every metric is ``None`` when the window cannot support it."""

    realized_vol_pct: Optional[float] = None   # daily sigma of log returns, in percent
    excess_kurtosis: Optional[float] = None    # 0 = normal, >0 = fat tails
    n_observations: int = 0                    # log returns behind these numbers
    vol_regime: str = "unknown"                # "low" | "normal" | "high" | "unknown"


def classify_vol_regime(realized_vol_pct: float | None) -> str:
    if realized_vol_pct is None:
        return "unknown"
    if realized_vol_pct < LOW_VOL_THRESHOLD_PCT:
        return "low"
    if realized_vol_pct > HIGH_VOL_THRESHOLD_PCT:
        return "high"
    return "normal"


def build_market_stats(closes: list[float]) -> MarketStats | None:
    """Regime statistics for the lookback window, or None when it is too short."""
    if len(closes) < MIN_CLOSES_FOR_STATS:
        return None
    returns = log_returns(closes)
    if not returns:
        return None
    sigma = std_return(returns)
    realized_vol_pct = round(sigma * 100, 4) if sigma is not None else None
    kurtosis = excess_kurtosis(returns)
    return MarketStats(
        realized_vol_pct=realized_vol_pct,
        excess_kurtosis=round(kurtosis, 4) if kurtosis is not None else None,
        n_observations=len(returns),
        vol_regime=classify_vol_regime(realized_vol_pct),
    )
