"""Unit tests for WS4 context enrichment — RSI + market regime stats, zero LLM.

``SimulationContext.rsi`` existed since Phase 2 but was never populated, so
every personality prompt was reading a null it had been told to ignore. These
tests pin that it is now filled from real closes, and that the regime stats
stay null rather than invented when the window is too short.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

import pytest

from ai.chains.financial_simulation_chain import (
    HIGH_VOL_THRESHOLD_PCT,
    LOW_VOL_THRESHOLD_PCT,
    build_simulation_context,
)
from core.domain.entities import DailyPrice
from core.domain.reporting import MarketSnapshot


def _price(day: date, close: float) -> DailyPrice:
    return DailyPrice(
        date=day,
        open=close * 0.99,
        high=close * 1.01,
        low=close * 0.98,
        close=close,
        volume=1_000_000.0,
        buy_volume=600_000.0,
        sell_volume=400_000.0,
        buy_sell_ratio=1.5,
        price_change_pct=1.0,
        volatility=3.2,
    )


def _snapshot(closes: list[float]) -> MarketSnapshot:
    start = date(2026, 1, 1)
    prices = [_price(start + timedelta(days=i), c) for i, c in enumerate(closes)]
    return MarketSnapshot(
        symbol="BTCUSDT",
        asset="Bitcoin",
        report_date=start + timedelta(days=max(len(closes) - 1, 0)),
        lookback_days=len(closes),
        prices=prices,
        latest_price=prices[-1] if prices else None,
        previous_price=prices[-2] if len(prices) > 1 else None,
    )


def _wave(n: int, daily_pct: float, base: float = 90_000.0) -> list[float]:
    """Alternating +/- daily_pct moves — a series with a known sigma."""
    closes = [base]
    for i in range(1, n):
        step = daily_pct if i % 2 else -daily_pct
        closes.append(closes[-1] * (1 + step / 100))
    return closes


# ── RSI ──────────────────────────────────────────────────────────────────────

def test_rsi_is_populated_from_real_closes() -> None:
    context = build_simulation_context(_snapshot(_wave(30, 2.0)))
    assert context.rsi is not None
    assert 0.0 <= context.rsi <= 100.0


def test_rsi_is_none_below_the_wilder_window() -> None:
    """RSI(14) needs 15 closes; below that it must stay null, never guessed."""
    context = build_simulation_context(_snapshot(_wave(10, 2.0)))
    assert context.rsi is None


def test_rsi_saturates_at_100_on_an_unbroken_uptrend() -> None:
    closes = [90_000.0 * (1.01 ** i) for i in range(30)]
    context = build_simulation_context(_snapshot(closes))
    assert context.rsi == pytest.approx(100.0, abs=1e-6)


# ── Market stats ─────────────────────────────────────────────────────────────

def test_market_stats_are_populated_and_self_describing() -> None:
    closes = _wave(30, 2.0)
    context = build_simulation_context(_snapshot(closes))

    stats = context.market_stats
    assert stats is not None
    assert stats.n_observations == len(closes) - 1     # log returns, not closes
    assert stats.realized_vol_pct == pytest.approx(2.0, abs=0.1)
    assert stats.vol_regime == "normal"


def test_market_stats_survive_a_window_too_short_for_rsi() -> None:
    """10 closes: no RSI, but 9 returns are enough for sigma."""
    context = build_simulation_context(_snapshot(_wave(10, 2.0)))
    assert context.rsi is None
    assert context.market_stats is not None
    assert context.market_stats.realized_vol_pct is not None


def test_market_stats_are_none_when_the_window_is_too_short() -> None:
    context = build_simulation_context(_snapshot(_wave(3, 2.0)))
    assert context.market_stats is None


def test_realized_vol_is_window_sigma_not_the_intraday_range() -> None:
    """The two 'volatility' numbers must not collapse into one.

    Every bar carries volatility=3.2 (its intraday range), while the closes
    move 1% a day. If these ever read the same, the builder is reading the
    wrong field.
    """
    context = build_simulation_context(_snapshot(_wave(30, 1.0)))
    assert context.volatility == pytest.approx(3.2)
    assert context.market_stats.realized_vol_pct == pytest.approx(1.0, abs=0.1)


# ── Regime bucketing (provisional thresholds) ────────────────────────────────

def test_quiet_series_is_a_low_vol_regime() -> None:
    context = build_simulation_context(_snapshot(_wave(30, 0.4)))
    assert context.market_stats.realized_vol_pct < LOW_VOL_THRESHOLD_PCT
    assert context.market_stats.vol_regime == "low"


def test_violent_series_is_a_high_vol_regime() -> None:
    context = build_simulation_context(_snapshot(_wave(30, 7.0)))
    assert context.market_stats.realized_vol_pct > HIGH_VOL_THRESHOLD_PCT
    assert context.market_stats.vol_regime == "high"


def test_excess_kurtosis_is_reported_when_computable() -> None:
    """One outlier day in an otherwise calm series must show up as fat-tailed."""
    closes = _wave(40, 0.5)
    closes.append(closes[-1] * 1.25)     # a single 25% shock
    context = build_simulation_context(_snapshot(closes))
    assert context.market_stats.excess_kurtosis is not None
    assert context.market_stats.excess_kurtosis > 0


# ── Degenerate input ─────────────────────────────────────────────────────────

def test_no_price_data_yields_null_stats_not_zeros() -> None:
    snapshot = MarketSnapshot(
        symbol="BTCUSDT",
        asset="Bitcoin",
        report_date=date(2026, 1, 15),
        lookback_days=30,
    )
    context = build_simulation_context(snapshot)
    assert context.rsi is None
    assert context.market_stats is None


def test_flat_series_has_zero_sigma_and_no_kurtosis() -> None:
    """A constant price has no variance, so the 4th moment is undefined."""
    context = build_simulation_context(_snapshot([90_000.0] * 30))
    stats = context.market_stats
    assert stats.realized_vol_pct == pytest.approx(0.0, abs=1e-9)
    assert stats.excess_kurtosis is None
    assert stats.vol_regime == "low"


def test_missing_sentiment_stays_null_not_neutral() -> None:
    """No sentiment row -> all five fields None, and the gap is disclosed.

    0.0 would be indistinguishable from a genuinely neutral measurement.
    """
    context = build_simulation_context(_snapshot(_wave(30, 2.0)))
    assert context.overall_sentiment is None
    assert context.politics_sentiment is None
    assert context.fed_sentiment is None
    assert context.trader_sentiment is None
    assert context.bitcoin_sentiment is None
    assert any("sentiment" in warning.lower() for warning in context.warnings)


def test_no_price_data_is_disclosed_in_warnings() -> None:
    """The degraded-context condition must reach the caller, not a dead local."""
    snapshot = MarketSnapshot(
        symbol="BTCUSDT",
        asset="Bitcoin",
        report_date=date(2026, 1, 15),
        lookback_days=30,
    )
    context = build_simulation_context(snapshot)
    assert "No price data available" in context.warnings


def test_market_stats_serialize_into_the_prompt_payload() -> None:
    """MM/GT prompts receive the context as JSON — the new block must appear."""
    context = build_simulation_context(_snapshot(_wave(30, 2.0)))
    payload = context.model_dump(mode="json")
    assert payload["rsi"] is not None
    assert payload["market_stats"]["vol_regime"] in {"low", "normal", "high"}
    assert not math.isnan(payload["market_stats"]["realized_vol_pct"])
