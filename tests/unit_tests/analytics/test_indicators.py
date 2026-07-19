"""RSI tests — pure, no network, no cost."""
from __future__ import annotations

import pytest

from core.analytics.indicators import latest_rsi, rsi_series


def test_short_series_returns_all_none() -> None:
    """RSI needs period+1 closes; anything shorter is None, never guessed."""
    closes = [100.0 + i for i in range(10)]
    assert rsi_series(closes, period=14) == [None] * 10
    assert latest_rsi(closes, period=14) is None


def test_monotonic_rise_gives_100() -> None:
    """No losses in the window means zero average loss, i.e. RSI = 100."""
    closes = [100.0 + i for i in range(30)]
    assert latest_rsi(closes) == pytest.approx(100.0)


def test_monotonic_fall_gives_0() -> None:
    closes = [200.0 - i for i in range(30)]
    assert latest_rsi(closes) == pytest.approx(0.0)


def test_first_defined_index_is_period() -> None:
    closes = [100.0 + (i % 3) for i in range(30)]
    series = rsi_series(closes, period=14)
    assert all(v is None for v in series[:14])
    assert series[14] is not None


def test_bounded_between_0_and_100() -> None:
    closes = [100.0, 102.0, 101.0, 105.0, 103.0, 108.0, 107.0, 110.0,
              109.0, 115.0, 112.0, 118.0, 116.0, 120.0, 119.0, 125.0,
              121.0, 128.0, 126.0, 130.0]
    for value in rsi_series(closes):
        if value is not None:
            assert 0.0 <= value <= 100.0


def test_matches_chart_builder_output() -> None:
    """Regression guard for the move out of infra/reporting/chart_builder.py.

    ChartBuilder._compute_rsi now delegates here; the report charts must not
    shift by a single decimal because of the refactor.
    """
    from infra.reporting.chart_builder import ChartBuilder

    closes = [100.0 + ((i * 7) % 11) - ((i * 3) % 5) for i in range(60)]
    assert ChartBuilder()._compute_rsi(closes) == rsi_series(closes)


def test_latest_rsi_returns_last_defined_value() -> None:
    closes = [100.0 + ((i * 5) % 9) for i in range(40)]
    assert latest_rsi(closes) == rsi_series(closes)[-1]
