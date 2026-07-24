"""Engine run mechanics tests (plan 006 D5/D6). Zero LLM, zero network."""
from __future__ import annotations

import time

import numpy as np
import pytest

from ai.engine.parameters import N_STATES, EngineParams, EngineStructure
from ai.engine.population_engine import run


def test_same_seed_identical_path():
    a = run(EngineParams(), seed=42, steps=100)
    b = run(EngineParams(), seed=42, steps=100)
    assert a.prices == b.prices
    assert a.state_fractions == b.state_fractions
    assert a.herding_direction == b.herding_direction


def test_different_seeds_differ():
    a = run(EngineParams(), seed=1, steps=100)
    b = run(EngineParams(), seed=2, steps=100)
    assert a.prices != b.prices


def test_prices_positive_and_finite():
    result = run(EngineParams(), seed=42, steps=400)
    prices = np.asarray(result.prices)
    assert np.all(prices > 0)
    assert np.all(np.isfinite(prices))


def test_series_lengths_consistent():
    steps = 250
    result = run(EngineParams(), seed=5, steps=steps)
    assert result.steps == steps
    assert len(result.prices) == steps + 1
    assert len(result.log_returns) == steps
    assert len(result.herding_direction) == steps
    assert len(result.herding_intensity) == steps
    assert len(result.excess_demand) == steps
    assert len(result.state_fractions) == steps


def test_state_fractions_are_distributions():
    result = run(EngineParams(), seed=9, steps=150)
    fractions = np.asarray(result.state_fractions)
    assert fractions.shape == (150, N_STATES)
    assert np.all(fractions >= 0.0)
    assert np.allclose(fractions.sum(axis=1), 1.0, atol=1e-9)


def test_structure_steps_used_when_steps_omitted():
    structure = EngineStructure(steps=50)
    result = run(EngineParams(), seed=3, structure=structure)
    assert result.steps == 50
    assert len(result.prices) == 51


def test_log_returns_match_prices():
    result = run(EngineParams(), seed=17, steps=60)
    recomputed = np.log(
        np.asarray(result.prices[1:]) / np.asarray(result.prices[:-1])
    )
    assert np.allclose(recomputed, np.asarray(result.log_returns), atol=1e-12)


def test_herding_and_excess_demand_bounded():
    result = run(EngineParams(), seed=23, steps=200)
    assert all(-1.0 <= h <= 1.0 for h in result.herding_direction)
    assert all(0.0 <= h <= 1.0 for h in result.herding_intensity)
    assert all(-1.0 <= e <= 1.0 for e in result.excess_demand)


def test_zero_noise_zero_impact_is_flat():
    """With no noise and no price impact, price must never move."""
    params = EngineParams(noise_sigma=0.0, a_up=0.001, a_down=0.001)
    structure = EngineStructure(max_step_impact=1e-12)
    result = run(params, seed=42, steps=80, structure=structure)
    assert all(p == pytest.approx(100.0, rel=1e-6) for p in result.prices)


def test_performance_smoke():
    """400 steps must stay far below the plan's generous 0.5 s CI bound."""
    started = time.perf_counter()
    run(EngineParams(), seed=42, steps=400)
    assert (time.perf_counter() - started) < 0.5


def test_result_is_json_safe():
    result = run(EngineParams(), seed=42, steps=20)
    payload = result.model_dump_json()
    assert '"seed":42' in payload.replace(" ", "")
