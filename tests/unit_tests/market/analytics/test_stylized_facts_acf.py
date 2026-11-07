"""Autocorrelation + volatility clustering — pure, deterministic."""
from __future__ import annotations

import pytest

from app.market.analytics.stylized_facts import (
    abs_return_acf,
    acf,
    volatility_clustering_score,
)


def test_alternating_series_has_lag1_near_minus_one() -> None:
    """+a,-a,+a,... is maximally anti-correlated at lag 1.

    The biased estimator scales the peak by (n-lag)/n, so with n=100 the exact
    value is -0.99, not -1.0.
    """
    series = [1.0, -1.0] * 50
    assert acf(series, 1) == pytest.approx(-0.99)


def test_alternating_series_has_lag2_at_biased_peak() -> None:
    series = [1.0, -1.0] * 50
    assert acf(series, 2) == pytest.approx(0.98)   # (100-2)/100


def test_constant_series_returns_none() -> None:
    """Zero variance means autocorrelation is undefined, not zero."""
    assert acf([0.5] * 20, 1) is None


def test_constant_series_with_float_residue_returns_none() -> None:
    """Regression: summing 0.01 a hundred times leaves ~7e-18 of residue.

    An absolute `variance > 0` guard divides that noise by itself and reports a
    near-perfect correlation. The guard is relative for exactly this reason.
    """
    assert acf([0.01] * 100, 1) is None
    assert acf([-0.01] * 100, 3) is None


def test_lag_not_shorter_than_series_returns_none() -> None:
    series = [1.0, 2.0, 3.0]
    assert acf(series, 3) is None
    assert acf(series, 10) is None
    assert acf(series, 0) is None
    assert acf(series, -1) is None


def test_persistent_series_has_positive_lag1() -> None:
    """A slowly drifting series is positively autocorrelated."""
    series = [float(i) for i in range(50)]
    assert acf(series, 1) > 0.8


def test_abs_return_acf_returns_all_requested_lags() -> None:
    returns = [0.01, -0.02, 0.03, -0.01] * 20
    result = abs_return_acf(returns)
    assert set(result) == {1, 5, 10, 20}
    assert all(v is not None for v in result.values())


def test_abs_return_acf_marks_unavailable_lags_none() -> None:
    result = abs_return_acf([0.01, -0.02, 0.03])
    assert result[1] is not None
    assert result[5] is None and result[10] is None and result[20] is None


def test_volatility_clustering_positive_for_clustered_series() -> None:
    """Alternating calm and turbulent blocks = textbook volatility clustering."""
    calm = [0.001, -0.001] * 25
    storm = [0.05, -0.05] * 25
    returns = (calm + storm) * 4
    score = volatility_clustering_score(returns)
    assert score is not None and score > 0.1


def test_volatility_clustering_none_for_constant_magnitude() -> None:
    """|r| constant -> undefined, and must not report a fabricated 0.895.

    Regression: with an absolute zero-variance guard this returned 0.895 — the
    mean of (n-lag)/n over lags 1..20, i.e. pure floating-point residue read as
    textbook volatility clustering.
    """
    assert volatility_clustering_score([0.01, -0.01] * 50) is None


def test_volatility_clustering_none_for_short_series() -> None:
    assert volatility_clustering_score([0.01]) is None
