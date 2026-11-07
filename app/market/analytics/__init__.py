"""app.market.analytics — pure-stdlib market statistics.

Public surface for the stylized-facts validation layer. See
``stylized_facts.py`` for what ``stylized_facts_distance`` measures.
"""
from __future__ import annotations

from app.market.analytics.indicators import DEFAULT_RSI_PERIOD, latest_rsi, rsi_series
from app.market.analytics.market_stats import (
    MarketStats,
    build_market_stats,
    classify_vol_regime,
)
from app.market.analytics.stylized_facts import (
    DEFAULT_ACF_LAGS,
    DEFAULT_FITNESS_WEIGHTS,
    FITNESS_METRIC_NAMES,
    MIN_OBS_MOMENTS,
    MIN_OBS_TAIL,
    DistanceResult,
    MetricContribution,
    StylizedFactsReport,
    abs_return_acf,
    acf,
    compute_stylized_facts,
    excess_kurtosis,
    herding_direction,
    herding_intensity,
    hill_tail_index,
    log_returns,
    mean_return,
    std_return,
    stylized_facts_distance,
    volatility_clustering_score,
)

__all__ = [
    "MarketStats",
    "build_market_stats",
    "classify_vol_regime",
    "DEFAULT_ACF_LAGS",
    "DEFAULT_FITNESS_WEIGHTS",
    "DEFAULT_RSI_PERIOD",
    "FITNESS_METRIC_NAMES",
    "MIN_OBS_MOMENTS",
    "MIN_OBS_TAIL",
    "DistanceResult",
    "MetricContribution",
    "StylizedFactsReport",
    "abs_return_acf",
    "acf",
    "compute_stylized_facts",
    "excess_kurtosis",
    "herding_direction",
    "herding_intensity",
    "hill_tail_index",
    "latest_rsi",
    "log_returns",
    "mean_return",
    "rsi_series",
    "std_return",
    "stylized_facts_distance",
    "volatility_clustering_score",
]
