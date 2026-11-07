"""log_returns / mean / std / excess_kurtosis — pure, hand-checked values."""
from __future__ import annotations

import math

import pytest

from app.market.analytics.stylized_facts import (
    MIN_OBS_MOMENTS,
    excess_kurtosis,
    log_returns,
    mean_return,
    std_return,
)


def test_log_returns_basic() -> None:
    prices = [100.0, 110.0, 99.0]
    returns = log_returns(prices)
    assert len(returns) == 2
    assert returns[0] == pytest.approx(math.log(1.1))
    assert returns[1] == pytest.approx(math.log(99.0 / 110.0))


def test_log_returns_skips_non_positive_prices() -> None:
    """A zero or negative print must be dropped, not crash the whole series."""
    assert log_returns([100.0, 0.0, 120.0]) == []
    assert len(log_returns([100.0, 110.0, 0.0, 120.0])) == 1


def test_log_returns_empty_and_single() -> None:
    assert log_returns([]) == []
    assert log_returns([100.0]) == []


def test_mean_and_std_match_hand_computation() -> None:
    returns = [0.01, -0.01, 0.02, -0.02]
    assert mean_return(returns) == pytest.approx(0.0)
    # population std: sqrt(mean of squares) since the mean is 0
    expected = math.sqrt(sum(x * x for x in returns) / 4)
    assert std_return(returns) == pytest.approx(expected)


def test_mean_and_std_guards() -> None:
    assert mean_return([]) is None
    assert std_return([]) is None
    assert std_return([0.01]) is None


def test_std_of_constant_series_is_zero() -> None:
    assert std_return([0.01] * 10) == pytest.approx(0.0)


def test_excess_kurtosis_of_symmetric_two_point_series() -> None:
    """±a alternating: E[(r-μ)^4]/σ^4 = 1, so excess kurtosis = -2 exactly."""
    returns = [0.01, -0.01] * 25
    assert excess_kurtosis(returns) == pytest.approx(-2.0)


def test_excess_kurtosis_detects_fat_tails() -> None:
    """One large outlier in a quiet series must push excess kurtosis well above 0."""
    quiet = [0.001, -0.001] * 50
    assert excess_kurtosis(quiet + [0.20]) > 10.0


def test_excess_kurtosis_guards() -> None:
    assert excess_kurtosis([0.01, 0.02]) is None              # n < MIN_OBS_MOMENTS
    assert excess_kurtosis([0.01] * MIN_OBS_MOMENTS) is None  # zero variance
    assert excess_kurtosis([]) is None
