"""stylized_facts_distance — the M3 GA fitness function and M2 realism score."""
from __future__ import annotations

import pytest

from core.analytics.stylized_facts import (
    DEFAULT_FITNESS_WEIGHTS,
    StylizedFactsReport,
    compute_stylized_facts,
    stylized_facts_distance,
)

# Measured on real BTCUSDT daily closes (400 bars, 2026-07-19).
REAL_BTC = StylizedFactsReport(
    label="btc_real",
    n_observations=400,
    std_return=0.0221,
    excess_kurtosis=7.0,
    acf_return_1=-0.01,
    acf_abs_1=0.205,
    acf_abs_5=0.141,
    acf_abs_10=0.12,
    hill_right=4.22,
    hill_left=3.41,
)


def _perturbed(**overrides) -> StylizedFactsReport:
    return REAL_BTC.model_copy(update={"label": "model", **overrides})


def test_identical_reports_have_zero_distance() -> None:
    result = stylized_facts_distance(REAL_BTC, REAL_BTC)
    assert result.distance == pytest.approx(0.0)
    assert result.skipped_metrics == []


def test_distance_is_non_negative() -> None:
    assert stylized_facts_distance(_perturbed(excess_kurtosis=0.0), REAL_BTC).distance >= 0.0


def test_larger_error_gives_larger_distance() -> None:
    close = stylized_facts_distance(_perturbed(excess_kurtosis=7.5), REAL_BTC)
    far = stylized_facts_distance(_perturbed(excess_kurtosis=15.0), REAL_BTC)
    assert far.distance > close.distance


def test_gaussian_like_model_is_penalised() -> None:
    """A model with no fat tails and no clustering must score worse than a close one."""
    gaussian = _perturbed(excess_kurtosis=0.0, acf_abs_1=0.0, acf_abs_5=0.0, acf_abs_10=0.0)
    realistic = _perturbed(excess_kurtosis=6.8, acf_abs_1=0.19)
    assert (
        stylized_facts_distance(gaussian, REAL_BTC).distance
        > stylized_facts_distance(realistic, REAL_BTC).distance
    )


def test_missing_metric_is_skipped_not_counted_as_zero() -> None:
    """A None metric must be reported as skipped, never silently scored as a match."""
    model = _perturbed(hill_left=None)
    result = stylized_facts_distance(model, REAL_BTC)
    assert "hill_left" in result.skipped_metrics
    assert all(c.metric != "hill_left" for c in result.contributions)


def test_skipping_does_not_reward_a_short_series() -> None:
    """Distance divides by the *used* weight, so dropping matched metrics cannot help.

    Without that division, a series too short for Hill estimates would simply
    lose two error terms and look more realistic than it is.
    """
    full = _perturbed(excess_kurtosis=14.0)          # tails match, kurtosis does not
    partial = full.model_copy(update={"hill_left": None, "hill_right": None})
    assert (
        stylized_facts_distance(partial, REAL_BTC).distance
        >= stylized_facts_distance(full, REAL_BTC).distance
    )


def test_zero_weight_metrics_are_excluded() -> None:
    """acf_return_1 ships with weight 0 — diagnostic only, never optimised."""
    assert DEFAULT_FITNESS_WEIGHTS["acf_return_1"] == 0.0
    result = stylized_facts_distance(_perturbed(acf_return_1=0.9), REAL_BTC)
    assert result.distance == pytest.approx(0.0)


def test_custom_weights_change_the_ranking() -> None:
    """Weighting decides which mismatch matters — verify it actually bites."""
    kurtosis_off = _perturbed(excess_kurtosis=14.0)
    kurtosis_only = {"excess_kurtosis": 1.0}
    clustering_only = {"acf_abs_1": 1.0}
    assert stylized_facts_distance(kurtosis_off, REAL_BTC, kurtosis_only).distance > 0.0
    assert stylized_facts_distance(kurtosis_off, REAL_BTC, clustering_only).distance == \
        pytest.approx(0.0)


def test_normalization_prevents_kurtosis_from_dominating() -> None:
    """The reason normalize defaults to True.

    A 20% relative error on std_return and a 20% relative error on
    excess_kurtosis should contribute comparably. Without normalisation the raw
    squared difference makes the kurtosis term ~10^5 times bigger, so the
    optimiser would effectively ignore volatility.
    """
    std_off = _perturbed(std_return=REAL_BTC.std_return * 1.2)
    kurt_off = _perturbed(excess_kurtosis=REAL_BTC.excess_kurtosis * 1.2)

    normalized_ratio = (
        stylized_facts_distance(kurt_off, REAL_BTC).distance
        / stylized_facts_distance(std_off, REAL_BTC).distance
    )
    raw_ratio = (
        stylized_facts_distance(kurt_off, REAL_BTC, normalize=False).distance
        / stylized_facts_distance(std_off, REAL_BTC, normalize=False).distance
    )
    assert normalized_ratio < 10
    assert raw_ratio > 1000


def test_contributions_sum_to_distance_and_are_ranked() -> None:
    result = stylized_facts_distance(
        _perturbed(excess_kurtosis=14.0, acf_abs_1=0.05), REAL_BTC
    )
    total = sum(c.contribution for c in result.contributions)
    assert total / result.weight_used == pytest.approx(result.distance)
    ranked = [c.contribution for c in result.contributions]
    assert ranked == sorted(ranked, reverse=True)


def test_no_shared_metrics_gives_zero_and_empty_weight() -> None:
    empty = StylizedFactsReport(label="empty")
    result = stylized_facts_distance(empty, empty)
    assert result.distance == pytest.approx(0.0)
    assert result.weight_used == pytest.approx(0.0)
    assert result.contributions == []


def _price_path(steps: list[float]) -> list[float]:
    prices = [100.0]
    for step in steps:
        prices.append(prices[-1] * step)
    return prices


def test_distance_against_computed_reports() -> None:
    """End-to-end: compute two fingerprints from price paths and compare them."""
    jumpy = _price_path(
        [1.05 if i % 37 == 0 else (1.001 if i % 2 else 0.999) for i in range(300)]
    )
    smooth = _price_path([1.002 if i % 2 else 0.998 for i in range(300)])

    jumpy_report = compute_stylized_facts(prices=jumpy, label="jumpy")
    smooth_report = compute_stylized_facts(prices=smooth, label="smooth")

    assert stylized_facts_distance(jumpy_report, jumpy_report).distance == pytest.approx(0.0)
    assert stylized_facts_distance(jumpy_report, smooth_report).distance > 0.0
    # the path with periodic shocks must show the fatter tails
    assert jumpy_report.excess_kurtosis > smooth_report.excess_kurtosis
