"""Unit tests for SimulationResult and related schemas."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from ai.schemas.simulation.game_theory import GameTheoryEvaluation, TrapType
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet, ScenarioType
from ai.schemas.simulation.simulation_result import SimulationResult


def _make_pressure() -> MarketPressureResult:
    decisions = [
        PersonalityDecision(
            personality_type=FinancialPersonalityType.FOMO_TRADER,
            action=MarketAction.BUY,
            confidence=0.7,
            capital_flow_score=0.5,
            market_impact=0.018,
        )
    ]
    return MarketPressureResult(
        total_buy_pressure=0.6,
        total_sell_pressure=0.2,
        total_hold_percentage=0.2,
        weighted_capital_flow=0.35,
        dominant_emotion="greed",
        net_market_bias="bullish",
        bias_strength=0.65,
        decisions=decisions,
    )


def test_simulation_result_assembles_correctly() -> None:
    result = SimulationResult(
        symbol="BTCUSDT",
        simulation_date=date(2026, 1, 15),
        market_pressure=_make_pressure(),
        scenarios=OracleScenarioSet(dominant_scenario=ScenarioType.BULL, overall_confidence=0.6),
        game_theory=GameTheoryEvaluation(trap_type=TrapType.NONE, short_term_bias="bullish"),
        market_maker=MarketMakerDecision(short_term_bias="bullish", utility_score=0.7),
        final_short_term_bias="bullish",
        final_medium_term_bias="neutral",
        final_confidence=0.65,
        invalidation_condition="RSI > 80 and volume drops",
        risk_warning="Overbought conditions may trigger pullback",
        generated_at=datetime(2026, 1, 15, 12, 0, 0),
    )
    assert result.symbol == "BTCUSDT"
    assert result.final_short_term_bias == "bullish"
    assert result.final_confidence == pytest.approx(0.65)
    assert result.warnings == []


def test_game_theory_disclaimer_is_populated() -> None:
    g = GameTheoryEvaluation()
    assert "Simulated" in g.disclaimer
    assert "Not financial advice" in g.disclaimer


def test_market_maker_disclaimer_is_populated() -> None:
    m = MarketMakerDecision()
    assert "Simulated" in m.disclaimer
    assert "Not financial advice" in m.disclaimer


def test_simulation_result_warnings_default_empty() -> None:
    result = SimulationResult(
        symbol="BTCUSDT",
        simulation_date=date.today(),
        market_pressure=_make_pressure(),
        scenarios=OracleScenarioSet(dominant_scenario=ScenarioType.BASE, overall_confidence=0.5),
        game_theory=GameTheoryEvaluation(),
        market_maker=MarketMakerDecision(),
        final_short_term_bias="neutral",
        final_medium_term_bias="neutral",
        final_confidence=0.5,
    )
    assert result.warnings == []
    assert result.generated_at is not None


# ── WS4: echoed ML fields + herding defaults ─────────────────────────────────

def test_ml_echo_fields_default_to_neutral() -> None:
    """Defaults keep pre-WS4 payloads valid when WS2 replays them from JSONB."""
    result = SimulationResult(
        symbol="BTCUSDT",
        simulation_date=date.today(),
        market_pressure=_make_pressure(),
        scenarios=OracleScenarioSet(dominant_scenario=ScenarioType.BASE, overall_confidence=0.5),
        game_theory=GameTheoryEvaluation(),
        market_maker=MarketMakerDecision(),
        final_short_term_bias="neutral",
        final_medium_term_bias="neutral",
        final_confidence=0.5,
    )
    assert result.ml_prediction == "NEUTRAL"
    assert result.ml_confidence == pytest.approx(0.5)
    assert result.latest_price == pytest.approx(0.0)


def test_ml_echo_fields_survive_a_json_round_trip() -> None:
    """The track-record evaluator reads these back out of a persisted payload."""
    result = SimulationResult(
        symbol="BTCUSDT",
        simulation_date=date(2026, 1, 15),
        market_pressure=_make_pressure(),
        scenarios=OracleScenarioSet(dominant_scenario=ScenarioType.BULL, overall_confidence=0.6),
        game_theory=GameTheoryEvaluation(),
        market_maker=MarketMakerDecision(),
        final_short_term_bias="bullish",
        final_medium_term_bias="bullish",
        final_confidence=0.7,
        ml_prediction="UP",
        ml_confidence=0.72,
        latest_price=95_000.0,
    )
    restored = SimulationResult.model_validate(result.model_dump(mode="json"))
    assert restored.ml_prediction == "UP"
    assert restored.ml_confidence == pytest.approx(0.72)
    assert restored.latest_price == pytest.approx(95_000.0)


def test_herding_fields_default_to_none_not_zero() -> None:
    """Unmeasured herding is null; zero would claim a balanced population."""
    pressure = _make_pressure()
    assert pressure.herding_intensity is None
    assert pressure.herding_direction is None
    assert pressure.capital_weighted_herding is None
