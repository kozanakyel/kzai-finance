"""core.analytics — pure-stdlib market statistics.

Public surface for the stylized-facts validation layer. See
``stylized_facts.py`` for why ``stylized_facts_distance`` is the shared
objective of the M2 realism score and the M3 genetic calibrator.
"""
from __future__ import annotations

from core.analytics.indicators import DEFAULT_RSI_PERIOD, latest_rsi, rsi_series
from core.analytics.stylized_facts import (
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

from core.analytics.market_stats import MarketStats, build_market_stats, classify_vol_regime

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
