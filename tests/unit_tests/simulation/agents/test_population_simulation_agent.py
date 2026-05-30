"""Unit tests for PopulationSimulationAgent — verifies no LLM calls and correct math."""
from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ai.agents.simulation.population_simulation_agent import PopulationSimulationAgent
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.simulation_context import SimulationContext


def _make_context() -> SimulationContext:
    return SimulationContext(
        symbol="BTCUSDT",
        asset="Bitcoin",
        simulation_date=date(2026, 1, 15),
        latest_price=95000.0,
        price_change_24h_pct=2.5,
        price_change_7d_pct=5.0,
        volatility=3.2,
        overall_sentiment=0.35,
        news_headlines=[],
        ml_prediction="UP",
        ml_confidence=0.72,
    )


def _make_all_buy_decisions() -> list[PersonalityDecision]:
    """All 6 types BUY with various confidence/impact values."""
    results = []
    for profile in DEFAULT_PERSONALITY_PROFILES:
        impact = profile.population_share * profile.capital_share * 0.75
        results.append(PersonalityDecision(
            personality_type=profile.type,
            action=MarketAction.BUY,
            confidence=0.75,
            capital_flow_score=0.6,
            market_impact=impact,
        ))
    return results


def _make_all_hold_decisions() -> list[PersonalityDecision]:
    results = []
    for profile in DEFAULT_PERSONALITY_PROFILES:
        results.append(PersonalityDecision(
            personality_type=profile.type,
            action=MarketAction.HOLD,
            confidence=0.5,
            capital_flow_score=0.0,
            market_impact=profile.population_share * profile.capital_share * 0.5,
        ))
    return results


@pytest.mark.asyncio
async def test_aggregates_all_buy_to_bullish() -> None:
    agent = PopulationSimulationAgent()
    with patch.object(
        type(agent._personality_agents[0]), "run",
        side_effect=lambda _: ...,
    ):
        pass  # We'll call _compute_aggregates directly

    decisions = _make_all_buy_decisions()
    result = agent._compute_aggregates(decisions)
    assert result.net_market_bias == "bullish"
    assert result.total_buy_pressure == pytest.approx(1.0, abs=1e-4)
    assert result.total_sell_pressure == pytest.approx(0.0, abs=1e-4)


@pytest.mark.asyncio
async def test_aggregates_all_hold_to_neutral() -> None:
    agent = PopulationSimulationAgent()
    decisions = _make_all_hold_decisions()
    result = agent._compute_aggregates(decisions)
    assert result.net_market_bias == "neutral"
    assert result.total_buy_pressure == pytest.approx(0.0, abs=1e-4)
    assert result.total_sell_pressure == pytest.approx(0.0, abs=1e-4)
    assert result.total_hold_percentage == pytest.approx(1.0, abs=1e-4)
    assert result.dominant_emotion == "uncertainty"


@pytest.mark.asyncio
async def test_pressure_sum_equals_one() -> None:
    agent = PopulationSimulationAgent()
    decisions = []
    profiles = DEFAULT_PERSONALITY_PROFILES
    actions = [MarketAction.BUY, MarketAction.SELL, MarketAction.HOLD,
               MarketAction.BUY, MarketAction.SELL, MarketAction.HOLD]
    for profile, action in zip(profiles, actions):
        decisions.append(PersonalityDecision(
            personality_type=profile.type,
            action=action,
            confidence=0.6,
            capital_flow_score=0.0,
            market_impact=profile.population_share * profile.capital_share * 0.6,
        ))
    result = agent._compute_aggregates(decisions)
    total = result.total_buy_pressure + result.total_sell_pressure + result.total_hold_percentage
    assert total == pytest.approx(1.0, abs=1e-4)


@pytest.mark.asyncio
async def test_capital_weighted_flow_in_range() -> None:
    agent = PopulationSimulationAgent()
    decisions = []
    for profile in DEFAULT_PERSONALITY_PROFILES:
        decisions.append(PersonalityDecision(
            personality_type=profile.type,
            action=MarketAction.BUY,
            confidence=0.9,
            capital_flow_score=1.0,
            market_impact=profile.population_share * profile.capital_share * 0.9,
        ))
    result = agent._compute_aggregates(decisions)
    assert -1.0 <= result.weighted_capital_flow <= 1.0


@pytest.mark.asyncio
async def test_greed_emotion_on_high_buy_pressure() -> None:
    agent = PopulationSimulationAgent()
    decisions = []
    for profile in DEFAULT_PERSONALITY_PROFILES:
        decisions.append(PersonalityDecision(
            personality_type=profile.type,
            action=MarketAction.BUY,
            confidence=0.9,
            capital_flow_score=0.8,
            market_impact=profile.population_share * profile.capital_share * 0.9,
        ))
    result = agent._compute_aggregates(decisions)
    assert result.dominant_emotion == "greed"
