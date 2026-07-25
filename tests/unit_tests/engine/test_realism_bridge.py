"""Realism bridge to core.analytics (plan 006 D6/D7). Zero LLM, zero network.

Mechanics only — the science claim ("kurtosis > 0, positive abs-ACF") lives in
the ``engine-realism`` CLI report, never in a test that would go red on an
honest negative result.
"""
from __future__ import annotations

import math

import pytest

from ai.engine.parameters import EngineParams, EngineStructure
from ai.engine.population_engine import (
    RealismReport,
    price_impact,
    realism,
    replicate,
    run,
)


def _real_prices(n: int = 200) -> list[float]:
    """A deterministic, non-degenerate pseudo-price series (no RNG needed)."""
    prices = [100.0]
    for i in range(n):
        move = 0.01 * math.sin(i * 0.7) + 0.003 * math.sin(i * 3.1) - 0.0005
        prices.append(prices[-1] * (1.0 + move))
    return prices


def test_asymmetric_impact_mechanics():
    """Symmetric excess demand, asymmetric defaults ⇒ down moves are larger."""
    params = EngineParams()          # a_down (0.07) > a_up (0.04)
    structure = EngineStructure()
    up = price_impact(params, structure, 0.5)
    down = price_impact(params, structure, -0.5)
    assert up > 0 > down
    assert abs(down) > abs(up)
    # Round trip of one symmetric shock pair ends below where it started.
    assert (1.0 + up) * (1.0 + down) < 1.0


def test_impact_clamped():
    params = EngineParams(a_down=0.8)
    structure = EngineStructure(max_step_impact=0.1)
    assert price_impact(params, structure, -1.0) == pytest.approx(-0.1)


def test_realism_report_shape():
    results = replicate(EngineParams(), seeds=[1, 2, 3], steps=120)
    report = realism(results, _real_prices())
    assert len(report.model_reports) == 3
    assert len(report.distances) == 3
    assert report.real_report.label == "real"
    assert set(report.mean_acf_abs.keys()) == {1, 5, 10, 20}
    assert report.mean_distance == pytest.approx(
        sum(d.distance for d in report.distances) / 3
    )


def test_realism_accepts_single_result():
    result = run(EngineParams(), seed=42, steps=120)
    report = realism(result, _real_prices())
    assert len(report.model_reports) == 1
    assert report.model_reports[0].label == "engine-seed-42"


def test_realism_empty_raises():
    with pytest.raises(ValueError):
        realism([], _real_prices())


def test_default_params_kurtosis_computable():
    """400 steps of default θ must produce a *computable* kurtosis (not None).

    Whether it is positive is the exit criterion — reported by the CLI, not
    asserted here.
    """
    result = run(EngineParams(), seed=42, steps=400)
    report = realism(result, _real_prices(400))
    kurtosis = report.mean_excess_kurtosis
    assert kurtosis is not None
    assert math.isfinite(kurtosis)


def test_realism_report_json_round_trip():
    """Proves the python-float boundary — numpy types would break this (D6)."""
    result = run(EngineParams(), seed=7, steps=100)
    report = realism(result, _real_prices())
    rebuilt = RealismReport.model_validate_json(report.model_dump_json())
    assert rebuilt.mean_distance == pytest.approx(report.mean_distance)
