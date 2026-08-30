"""Integration tests for FinancialSimulationChain with mocked LLM services.

These tests verify the full pipeline wires together correctly without
making real LLM API calls.  Each LLM service is replaced with an AsyncMock
returning a plausible response.

The mocks must return **parsed schema objects**, not JSON strings: every
`*Service.execute()` in `ai/services/simulation/` is typed
`-> Schema` and does the `json.loads` itself.  Returning strings here made all
agents raise `AttributeError`, silently fall back to their neutral defaults, and
the chain then only ever exercised the fallback path.
"""
from __future__ import annotations

import asyncio
import json
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ai.chains.financial_simulation_chain import (
    FinancialSimulationChain,
    build_simulation_context,
)
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.game_theory import GameTheoryEvaluation, TrapType
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet, ScenarioType
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.schemas.simulation.simulation_result import SimulationResult
from core.domain.entities import DailyFeatures, DailyPrice, DailySentiment, PredictionResult
from core.domain.reporting import MarketSnapshot


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_daily_price(d: date, close: float = 95000.0) -> DailyPrice:
    return DailyPrice(
        date=d,
        open=close * 0.99,
        high=close * 1.01,
        low=close * 0.98,
        close=close,
        volume=1_000_000.0,
        buy_volume=600_000.0,
        sell_volume=400_000.0,
        buy_sell_ratio=1.5,
        price_change_pct=2.5,
        volatility=3.2,
    )


def _make_sentiment(d: date) -> DailySentiment:
    return DailySentiment(
        date=d,
        source="test",
        overall_sentiment=0.35,
        politics_sentiment=0.1,
        fed_sentiment=-0.05,
        trader_sentiment=0.4,
        bitcoin_sentiment=0.5,
    )


def _make_prediction() -> PredictionResult:
    from core.domain.entities import PriceDirection
    return PredictionResult(
        prediction_date=date(2026, 1, 15),
        predicted_direction=PriceDirection.UP,
        confidence=0.72,
        explanation="Strong uptrend.",
        feature_importance={},
    )


def _make_snapshot() -> MarketSnapshot:
    today = date(2026, 1, 15)
    yesterday = date(2026, 1, 14)
    price = _make_daily_price(today)
    prev_price = _make_daily_price(yesterday, close=93000.0)
    sentiment = _make_sentiment(today)

    return MarketSnapshot(
        symbol="BTCUSDT",
        asset="Bitcoin",
        report_date=today,
        lookback_days=7,
        prices=[prev_price, price],
        sentiments=[sentiment],
        features=[],
        prediction=_make_prediction(),
        latest_price=price,
        previous_price=prev_price,
        latest_sentiment=sentiment,
        latest_features=None,
    )


def _personality_decision(ptype: str, action: str = "BUY") -> PersonalityDecision:
    return PersonalityDecision.model_validate({
        "personality_type": ptype,
        "action": action,
        "confidence": 0.75,
        "capital_flow_score": 0.6,
        "time_horizon": "short_term",
        "risk_level": "medium",
        "reasoning": "Test reasoning for simulation.",
    })


def _scenario_set() -> OracleScenarioSet:
    return OracleScenarioSet.model_validate({
        "scenarios": [
            {
                "scenario_type": "bull",
                "probability": 0.45,
                "price_target_pct": 8.0,
                "key_catalyst": "ETF inflows and halving momentum",
                "narrative": "BTC breaks ATH on institutional demand.",
                "invalidation_condition": "Close below 90k for 3 days",
            },
            {
                "scenario_type": "base",
                "probability": 0.35,
                "price_target_pct": 2.0,
                "key_catalyst": "Sideways consolidation",
                "narrative": "Market digests recent gains.",
                "invalidation_condition": "Break above 100k or below 90k",
            },
            {
                "scenario_type": "bear",
                "probability": 0.20,
                "price_target_pct": -10.0,
                "key_catalyst": "Macro risk-off event",
                "narrative": "Risk-off sentiment drives correction.",
                "invalidation_condition": "Price holds above 92k",
            },
        ],
        "dominant_scenario": "bull",
        "overall_confidence": 0.70,
    })


def _market_maker_decision() -> MarketMakerDecision:
    return MarketMakerDecision.model_validate({
        "short_term_bias": "bullish",
        "long_term_bias": "neutral",
        "preferred_strategy": "accumulation_on_dips",
        "liquidity_hunt_zone": "88000-90000",
        "utility_score": 0.65,
        "risk_to_strategy": "Macro shock",
        "disclaimer": "Simulated market maker incentive analysis. Not financial advice.",
    })


def _game_theory_evaluation() -> GameTheoryEvaluation:
    return GameTheoryEvaluation.model_validate({
        "trap_type": "none",
        "trap_probability": 0.15,
        "dominant_group": "institutional_buyers",
        "payoff_summary": "Buyers have higher expected payoff at current levels.",
        "strategic_interpretation": "Whales are likely accumulating before a move.",
        "short_term_bias": "bullish",
        "medium_term_risk": "moderate",
        "disclaimer": "Simulated analysis only. Not financial advice.",
    })


# ---------------------------------------------------------------------------
# Test: build_simulation_context
# ---------------------------------------------------------------------------

def test_build_simulation_context_from_snapshot() -> None:
    snapshot = _make_snapshot()
    ctx = build_simulation_context(snapshot)
    assert isinstance(ctx, SimulationContext)
    assert ctx.symbol == "BTCUSDT"
    assert ctx.latest_price == pytest.approx(95000.0)
    # XGBoost removed 2026-08-15: the context carries no quant signal. The
    # fields were dropped from the schema, not nulled, so absence is the
    # assertion — an attribute reappearing means the signal crept back in.
    assert not hasattr(ctx, "ml_prediction")
    assert not hasattr(ctx, "ml_confidence")
    assert ctx.overall_sentiment == pytest.approx(0.35)
    # Two closes is below every window: RSI(14) needs 15, the moments need 5.
    # Null here is the correct answer, not a gap to fill in.
    assert ctx.rsi is None
    assert ctx.market_stats is None


def test_build_simulation_context_no_price_returns_zero_defaults() -> None:
    snapshot = MarketSnapshot(
        symbol="ETHUSDT",
        asset="Ethereum",
        report_date=date(2026, 1, 15),
        lookback_days=7,
    )
    ctx = build_simulation_context(snapshot)
    assert ctx.latest_price == pytest.approx(0.0)
    assert not hasattr(ctx, "ml_prediction")
    assert ctx.rsi is None
    assert ctx.market_stats is None


# ---------------------------------------------------------------------------
# Test: full chain (mocked LLM)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_simulation_chain_returns_simulation_result() -> None:
    """Full chain runs with mocked LLM; all fields are populated."""
    snapshot = _make_snapshot()

    personality_responses = {
        ptype: _personality_decision(ptype.value)
        for ptype in FinancialPersonalityType
    }

    def _make_personality_mock(ptype: FinancialPersonalityType):
        mock = AsyncMock(return_value=personality_responses[ptype])
        return mock

    with (
        patch("ai.services.simulation.scenario_generator_service.ScenarioGeneratorService.execute",
              new=AsyncMock(return_value=_scenario_set())),
        patch("ai.services.simulation.market_maker_service.MarketMakerService.execute",
              new=AsyncMock(return_value=_market_maker_decision())),
        patch("ai.services.simulation.game_theory_service.GameTheoryService.execute",
              new=AsyncMock(return_value=_game_theory_evaluation())),
        patch("ai.services.simulation.personality_decision_service.PersonalityDecisionService.execute",
              new=AsyncMock(side_effect=lambda prompt: _personality_decision("fomo_trader"))),
    ):
        chain = FinancialSimulationChain()
        result = await chain.run(snapshot)

    assert isinstance(result, SimulationResult)
    assert result.symbol == "BTCUSDT"
    assert result.simulation_date == date(2026, 1, 15)
    assert result.final_short_term_bias in {"bullish", "bearish", "neutral"}
    assert result.final_medium_term_bias in {"bullish", "bearish", "neutral"}
    assert 0.0 <= result.final_confidence <= 1.0
    assert isinstance(result.market_pressure, MarketPressureResult)
    assert isinstance(result.scenarios, OracleScenarioSet)
    assert isinstance(result.game_theory, GameTheoryEvaluation)
    assert isinstance(result.market_maker, MarketMakerDecision)
    assert isinstance(result.generated_at, datetime)
    assert isinstance(result.warnings, list)

    # XGBoost removed 2026-08-15: the result carries no quant signal at all,
    # so there is no field left to store a placeholder call in.
    assert not hasattr(result, "ml_prediction")
    assert not hasattr(result, "ml_confidence")
    assert result.latest_price == pytest.approx(95000.0)

    # WS4: herding is computed by the zero-LLM population agent, so it is
    # populated even though every personality service is mocked. All 6 mocked
    # archetypes BUY, so the crowd is maximally one-sided.
    assert result.market_pressure.herding_intensity == pytest.approx(1.0, abs=1e-4)
    assert result.market_pressure.herding_direction == pytest.approx(1.0, abs=1e-4)
    assert result.market_pressure.capital_weighted_herding == pytest.approx(1.0, abs=1e-4)


@pytest.mark.asyncio
async def test_simulation_chain_result_is_json_serializable() -> None:
    """SimulationResult must be JSON-serializable (for pipeline integration)."""
    snapshot = _make_snapshot()

    with (
        patch("ai.services.simulation.scenario_generator_service.ScenarioGeneratorService.execute",
              new=AsyncMock(return_value=_scenario_set())),
        patch("ai.services.simulation.market_maker_service.MarketMakerService.execute",
              new=AsyncMock(return_value=_market_maker_decision())),
        patch("ai.services.simulation.game_theory_service.GameTheoryService.execute",
              new=AsyncMock(return_value=_game_theory_evaluation())),
        patch("ai.services.simulation.personality_decision_service.PersonalityDecisionService.execute",
              new=AsyncMock(side_effect=lambda prompt: _personality_decision("fomo_trader"))),
    ):
        chain = FinancialSimulationChain()
        result = await chain.run(snapshot)

    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    loaded = json.loads(serialized)
    assert loaded["symbol"] == "BTCUSDT"
    assert "final_short_term_bias" in loaded
    assert "market_pressure" in loaded
    assert "scenarios" in loaded


@pytest.mark.asyncio
async def test_simulation_chain_scenario_count_in_range() -> None:
    """OracleScenarioSet should have 3-5 scenarios."""
    snapshot = _make_snapshot()

    with (
        patch("ai.services.simulation.scenario_generator_service.ScenarioGeneratorService.execute",
              new=AsyncMock(return_value=_scenario_set())),
        patch("ai.services.simulation.market_maker_service.MarketMakerService.execute",
              new=AsyncMock(return_value=_market_maker_decision())),
        patch("ai.services.simulation.game_theory_service.GameTheoryService.execute",
              new=AsyncMock(return_value=_game_theory_evaluation())),
        patch("ai.services.simulation.personality_decision_service.PersonalityDecisionService.execute",
              new=AsyncMock(side_effect=lambda prompt: _personality_decision("fomo_trader"))),
    ):
        chain = FinancialSimulationChain()
        result = await chain.run(snapshot)

    assert 3 <= len(result.scenarios.scenarios) <= 5


@pytest.mark.asyncio
async def test_simulation_chain_market_pressure_sums_to_one() -> None:
    """buy + sell + hold pressures must sum to ~1.0."""
    snapshot = _make_snapshot()

    with (
        patch("ai.services.simulation.scenario_generator_service.ScenarioGeneratorService.execute",
              new=AsyncMock(return_value=_scenario_set())),
        patch("ai.services.simulation.market_maker_service.MarketMakerService.execute",
              new=AsyncMock(return_value=_market_maker_decision())),
        patch("ai.services.simulation.game_theory_service.GameTheoryService.execute",
              new=AsyncMock(return_value=_game_theory_evaluation())),
        patch("ai.services.simulation.personality_decision_service.PersonalityDecisionService.execute",
              new=AsyncMock(side_effect=lambda prompt: _personality_decision("fomo_trader"))),
    ):
        chain = FinancialSimulationChain()
        result = await chain.run(snapshot)

    mp = result.market_pressure
    total = mp.total_buy_pressure + mp.total_sell_pressure + mp.total_hold_percentage
    assert total == pytest.approx(1.0, abs=1e-4)


@pytest.mark.asyncio
async def test_simulation_chain_game_theory_has_disclaimer() -> None:
    snapshot = _make_snapshot()

    with (
        patch("ai.services.simulation.scenario_generator_service.ScenarioGeneratorService.execute",
              new=AsyncMock(return_value=_scenario_set())),
        patch("ai.services.simulation.market_maker_service.MarketMakerService.execute",
              new=AsyncMock(return_value=_market_maker_decision())),
        patch("ai.services.simulation.game_theory_service.GameTheoryService.execute",
              new=AsyncMock(return_value=_game_theory_evaluation())),
        patch("ai.services.simulation.personality_decision_service.PersonalityDecisionService.execute",
              new=AsyncMock(side_effect=lambda prompt: _personality_decision("fomo_trader"))),
    ):
        chain = FinancialSimulationChain()
        result = await chain.run(snapshot)

    assert len(result.game_theory.disclaimer) > 0
    assert len(result.market_maker.disclaimer) > 0


@pytest.mark.asyncio
async def test_simulation_chain_survives_llm_failures() -> None:
    """Chain should complete and return a result even if all LLM calls fail."""
    snapshot = _make_snapshot()

    with (
        patch("ai.services.simulation.scenario_generator_service.ScenarioGeneratorService.execute",
              new=AsyncMock(side_effect=RuntimeError("API down"))),
        patch("ai.services.simulation.market_maker_service.MarketMakerService.execute",
              new=AsyncMock(side_effect=RuntimeError("API down"))),
        patch("ai.services.simulation.game_theory_service.GameTheoryService.execute",
              new=AsyncMock(side_effect=RuntimeError("API down"))),
        patch("ai.services.simulation.personality_decision_service.PersonalityDecisionService.execute",
              new=AsyncMock(side_effect=RuntimeError("API down"))),
    ):
        chain = FinancialSimulationChain()
        result = await chain.run(snapshot)

    assert isinstance(result, SimulationResult)
    assert result.final_short_term_bias in {"bullish", "bearish", "neutral"}
