"""compute_stylized_facts contract — nullability and short-series honesty."""
from __future__ import annotations

import math

import pytest

from app.market.analytics.stylized_facts import (
    FITNESS_METRIC_NAMES,
    MIN_OBS_TAIL,
    StylizedFactsReport,
    compute_stylized_facts,
)


def _walk(n: int) -> list[float]:
    """Deterministic price path with genuinely distinct step sizes.

    Incommensurable sine frequencies give a repeatable path where no two return
    magnitudes tie — a modulo-based generator produces only a handful of distinct
    values, which ties the Hill tail and makes it unmeasurable.
    """
    prices = [100.0]
    for i in range(n):
        step = 1.0 + 0.012 * math.sin(i * 1.7) + 0.005 * math.sin(i * 0.37)
        prices.append(prices[-1] * step)
    return prices


def test_requires_exactly_one_input() -> None:
    with pytest.raises(ValueError):
        compute_stylized_facts()
    with pytest.raises(ValueError):
        compute_stylized_facts(prices=[1.0, 2.0], returns=[0.1])


def test_prices_and_returns_paths_agree() -> None:
    from app.market.analytics.stylized_facts import log_returns

    prices = _walk(300)
    from_prices = compute_stylized_facts(prices=prices, label="p")
    from_returns = compute_stylized_facts(returns=log_returns(prices), label="r")

    assert from_prices.n_observations == from_returns.n_observations
    assert from_prices.excess_kurtosis == pytest.approx(from_returns.excess_kurtosis)
    assert from_prices.acf_abs_1 == pytest.approx(from_returns.acf_abs_1)


def test_n_observations_is_return_count_not_price_count() -> None:
    report = compute_stylized_facts(prices=_walk(300))
    assert report.n_observations == 300  # 301 prices -> 300 returns


def test_empty_input_yields_all_none_and_full_skip_list() -> None:
    report = compute_stylized_facts(returns=[])
    assert report.n_observations == 0
    assert set(report.skipped_metrics) == set(FITNESS_METRIC_NAMES)
    for name in FITNESS_METRIC_NAMES:
        assert getattr(report, name) is None


def test_short_series_skips_tail_metrics_only() -> None:
    """A 40-day window can support moments but not a credible tail index."""
    report = compute_stylized_facts(prices=_walk(40))
    assert report.excess_kurtosis is not None
    assert report.acf_abs_1 is not None
    assert report.hill_right is None and report.hill_left is None
    assert "hill_right" in report.skipped_metrics
    assert "hill_left" in report.skipped_metrics
    assert "excess_kurtosis" not in report.skipped_metrics


def test_long_series_populates_tail_metrics() -> None:
    report = compute_stylized_facts(prices=_walk(4 * MIN_OBS_TAIL))
    assert report.hill_right is not None
    assert report.hill_left is not None


def test_skipped_metrics_exactly_matches_the_none_fields() -> None:
    report = compute_stylized_facts(prices=_walk(30))
    nones = {name for name in FITNESS_METRIC_NAMES if getattr(report, name) is None}
    assert set(report.skipped_metrics) == nones


def test_available_metrics_excludes_none_values() -> None:
    report = compute_stylized_facts(prices=_walk(40))
    available = report.available_metrics()
    assert "hill_right" not in available
    assert "excess_kurtosis" in available
    assert all(isinstance(v, float) for v in available.values())


def test_label_is_preserved() -> None:
    assert compute_stylized_facts(prices=_walk(60), label="recent_90d").label == "recent_90d"


def test_report_is_json_serialisable() -> None:
    """Reports get persisted and shipped to the app, so this must round-trip."""
    report = compute_stylized_facts(prices=_walk(300), label="full")
    restored = StylizedFactsReport.model_validate_json(report.model_dump_json())
    assert restored == report
