"""Hill tail-index estimator — deterministic Pareto grids, no RNG, no flakiness."""
from __future__ import annotations

import pytest

from app.market.analytics.stylized_facts import MIN_OBS_TAIL, hill_tail_index


def _pareto_grid(alpha: float, n: int) -> list[float]:
    """Exact quantiles of a Pareto(alpha) with x_min=1: x_i = (1-u_i)^(-1/alpha).

    Using quantiles instead of random draws makes the expected estimate a fixed
    number, so this test can never flake.
    """
    return [(1.0 - i / (n + 1)) ** (-1.0 / alpha) for i in range(1, n + 1)]


def test_recovers_alpha_2_from_right_tail() -> None:
    estimate = hill_tail_index(_pareto_grid(2.0, 400), side="right")
    assert estimate == pytest.approx(2.0, abs=0.5)


def test_recovers_alpha_2_from_left_tail() -> None:
    negated = [-x for x in _pareto_grid(2.0, 400)]
    estimate = hill_tail_index(negated, side="left")
    assert estimate == pytest.approx(2.0, abs=0.5)


def test_recovers_alpha_3() -> None:
    estimate = hill_tail_index(_pareto_grid(3.0, 400), side="right")
    assert estimate == pytest.approx(3.0, abs=0.5)


def test_fatter_tail_gives_smaller_index() -> None:
    """The whole point of the metric: smaller alpha == fatter tail."""
    fat = hill_tail_index(_pareto_grid(1.5, 400), side="right")
    thin = hill_tail_index(_pareto_grid(4.0, 400), side="right")
    assert fat < thin


def test_estimate_improves_with_sample_size() -> None:
    """Hill is biased upward for small k; the bias must shrink as n grows."""
    small = hill_tail_index(_pareto_grid(2.0, 100), side="right")
    large = hill_tail_index(_pareto_grid(2.0, 1000), side="right")
    assert abs(large - 2.0) < abs(small - 2.0)


def test_below_minimum_tail_observations_returns_none() -> None:
    """Never fake a tail estimate from a handful of points."""
    assert hill_tail_index(_pareto_grid(2.0, MIN_OBS_TAIL - 1), side="right") is None


def test_at_minimum_tail_observations_returns_value() -> None:
    assert hill_tail_index(_pareto_grid(2.0, MIN_OBS_TAIL), side="right") is not None


def test_only_the_requested_side_is_counted() -> None:
    """An all-positive series has no left tail at all."""
    positives = _pareto_grid(2.0, 400)
    assert hill_tail_index(positives, side="left") is None
    assert hill_tail_index(positives, side="right") is not None


def test_asymmetric_tails_are_measured_separately() -> None:
    """Real markets crash harder than they pump — the two sides must differ."""
    returns = [x / 100 for x in _pareto_grid(4.0, 200)]          # thin right tail
    returns += [-x / 100 for x in _pareto_grid(1.5, 200)]        # fat left tail
    right = hill_tail_index(returns, side="right")
    left = hill_tail_index(returns, side="left")
    assert left < right


def test_tied_tail_returns_none() -> None:
    """Regression: a fully tied top-k made the estimate explode to ~5e14.

    Discrete or degenerate series (a periodic generator, a rounded feed) can have
    every one of the k largest magnitudes equal, so the log-spread is 0. That is
    an unmeasurable tail, not an infinitely thin one.
    """
    assert hill_tail_index([0.012] * 200, side="right") is None
    assert hill_tail_index([-0.012] * 200, side="left") is None


def test_almost_tied_tail_returns_none() -> None:
    """Only the top-k matters — ties there kill the estimate even if the rest vary."""
    tied_head = [1.0] * 40 + [0.5 - i / 1000 for i in range(200)]
    assert hill_tail_index(tied_head, side="right") is None


def test_invalid_side_raises() -> None:
    with pytest.raises(ValueError):
        hill_tail_index(_pareto_grid(2.0, 100), side="both")
