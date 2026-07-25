"""Unit tests for `ai/engine/forecast.py` — hand-computable replication math.

Zero I/O, zero LLM: every expected number below is derivable by hand from the
synthetic `EngineRunResult`s. Nothing here asserts a forecast is directionally
*right* — only that the arithmetic is.
"""
from __future__ import annotations

import pytest

from ai.engine import EngineRunResult, derive_forecast


def _run(prices: list[float], state_end: list[float] | None = None) -> EngineRunResult:
    steps = len(prices) - 1
    fractions = state_end or [0.1, 0.2, 0.1, 0.4, 0.1, 0.1]
    return EngineRunResult(
        seed=1,
        steps=steps,
        prices=prices,
        log_returns=[0.0] * steps,
        herding_direction=[0.5] * steps,
        herding_intensity=[0.25] * steps,
        excess_demand=[0.1] * steps,
        state_fractions=[list(fractions) for _ in range(steps)],
        elapsed_ms=1.0,
    )


def test_agreement_fractions_and_direction_by_hand() -> None:
    results = [
        _run([100.0, 102.0, 104.0]),   # +2.0% at h=1 → UP
        _run([100.0, 98.5, 97.0]),     # −1.5% → DOWN
        _run([100.0, 100.5, 101.0]),   # +0.5% → NEUTRAL
        _run([100.0, 103.0, 105.0]),   # +3.0% → UP
    ]
    fc = derive_forecast(results, horizon_steps=1, threshold_pct=1.0)

    assert fc.n_replications == 4
    assert fc.p_up == pytest.approx(0.5)
    assert fc.p_down == pytest.approx(0.25)
    assert fc.p_neutral == pytest.approx(0.25)
    assert fc.direction == "UP"
    assert fc.confidence == pytest.approx(0.5)
    assert fc.mean_return_pct == pytest.approx((2.0 - 1.5 + 0.5 + 3.0) / 4)
    assert fc.median_return_pct == pytest.approx((0.5 + 2.0) / 2)
    assert fc.per_replication_return_pct == pytest.approx([2.0, -1.5, 0.5, 3.0])


def test_down_direction() -> None:
    results = [
        _run([100.0, 97.0]),
        _run([100.0, 96.0]),
        _run([100.0, 100.2]),
    ]
    fc = derive_forecast(results, horizon_steps=1, threshold_pct=1.0)
    assert fc.direction == "DOWN"
    assert fc.confidence == pytest.approx(2 / 3)


def test_tie_resolves_to_neutral() -> None:
    """No replication agreement means no direction — even with p_neutral = 0."""
    results = [
        _run([100.0, 105.0]),
        _run([100.0, 95.0]),
    ]
    fc = derive_forecast(results, horizon_steps=1, threshold_pct=1.0)
    assert fc.direction == "NEUTRAL"
    assert fc.confidence == pytest.approx(0.0)
    assert fc.p_up == pytest.approx(0.5)
    assert fc.p_down == pytest.approx(0.5)


def test_horizon_uses_cumulative_return() -> None:
    """+0.6% per step clears a 1% threshold at h=2 but not at h=1."""
    prices = [100.0, 100.6, 101.2036]
    fc1 = derive_forecast([_run(prices)], horizon_steps=1, threshold_pct=1.0)
    fc2 = derive_forecast([_run(prices)], horizon_steps=2, threshold_pct=1.0)
    assert fc1.direction == "NEUTRAL"
    assert fc2.direction == "UP"


def test_state_mix_and_dominant_state() -> None:
    fractions = [0.1, 0.2, 0.1, 0.4, 0.1, 0.1]  # STATE_ORDER
    fc = derive_forecast(
        [_run([100.0, 102.0], state_end=fractions)],
        horizon_steps=1,
        threshold_pct=1.0,
    )
    assert fc.buy_fraction == pytest.approx(0.3)   # accumulating + fomo
    assert fc.sell_fraction == pytest.approx(0.2)  # exiting + panic
    assert fc.hold_fraction == pytest.approx(0.5)
    assert fc.dominant_state == "holding"
    assert fc.mean_excess_demand == pytest.approx(0.1)
    assert fc.mean_herding_direction == pytest.approx(0.5)
    assert fc.mean_herding_intensity == pytest.approx(0.25)


def test_determinism() -> None:
    results = [_run([100.0, 102.0, 104.0]), _run([100.0, 99.0, 98.0])]
    a = derive_forecast(results, horizon_steps=2, threshold_pct=1.0)
    b = derive_forecast(results, horizon_steps=2, threshold_pct=1.0)
    assert a == b


def test_empty_results_raise() -> None:
    with pytest.raises(ValueError):
        derive_forecast([], horizon_steps=1, threshold_pct=1.0)


def test_bad_horizons_raise() -> None:
    run = _run([100.0, 101.0])
    with pytest.raises(ValueError):
        derive_forecast([run], horizon_steps=0, threshold_pct=1.0)
    with pytest.raises(ValueError):
        derive_forecast([run], horizon_steps=2, threshold_pct=1.0)
