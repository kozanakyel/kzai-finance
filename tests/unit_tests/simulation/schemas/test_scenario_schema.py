"""Unit tests for scenario Pydantic schemas."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from ai.schemas.simulation.scenario import FutureScenario, OracleScenarioSet, ScenarioType


def test_future_scenario_valid() -> None:
    s = FutureScenario(
        scenario_type=ScenarioType.BULL,
        probability=0.35,
        price_target_pct=15.0,
        key_catalyst="ETF inflow surge",
        narrative="Institutional demand drives price above resistance.",
        invalidation_condition="ETF outflows exceed $500M",
    )
    assert s.scenario_type == ScenarioType.BULL
    assert s.probability == pytest.approx(0.35)


def test_future_scenario_invalid_probability() -> None:
    with pytest.raises(ValidationError):
        FutureScenario(
            scenario_type=ScenarioType.BEAR,
            probability=1.5,  # > 1.0
            price_target_pct=-20.0,
            key_catalyst="Regulatory ban",
            narrative="...",
            invalidation_condition="...",
        )


def test_oracle_scenario_set_valid() -> None:
    scenarios = [
        FutureScenario(scenario_type=ScenarioType.BULL, probability=0.35, price_target_pct=12.0, key_catalyst="A", narrative="B", invalidation_condition="C"),
        FutureScenario(scenario_type=ScenarioType.BASE, probability=0.45, price_target_pct=2.0, key_catalyst="D", narrative="E", invalidation_condition="F"),
        FutureScenario(scenario_type=ScenarioType.BEAR, probability=0.20, price_target_pct=-15.0, key_catalyst="G", narrative="H", invalidation_condition="I"),
    ]
    oss = OracleScenarioSet(scenarios=scenarios, dominant_scenario=ScenarioType.BASE, overall_confidence=0.7)
    assert len(oss.scenarios) == 3
    assert oss.dominant_scenario == ScenarioType.BASE


def test_oracle_scenario_set_all_types() -> None:
    types = set(ScenarioType)
    assert ScenarioType.SHOCK in types
    assert ScenarioType.LIQUIDITY_SQUEEZE in types
    assert len(types) == 5


def test_bear_scenario_has_negative_price_target() -> None:
    s = FutureScenario(
        scenario_type=ScenarioType.BEAR,
        probability=0.2,
        price_target_pct=-20.0,
        key_catalyst="Crash",
        narrative="...",
        invalidation_condition="...",
    )
    assert s.price_target_pct < 0
