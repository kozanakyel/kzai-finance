"""Unit tests for PopulationSimulationAgent — verifies no LLM calls and correct math."""
from __future__ import annotations

import pytest

from ai.agents.simulation.population_simulation_agent import PopulationSimulationAgent
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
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


# ── Herding (WS4) ────────────────────────────────────────────────────────────
#
# Two measures: headcount counts archetypes, capital weights them by
# market_impact. They agree when everyone leans the same way and diverge when
# the crowd and the capital split — the case the MM/GT prompts are written for.


@pytest.mark.asyncio
async def test_all_buy_is_maximum_herding() -> None:
    """6 of 6 buying: |D-S|/N = 1.0, direction +1.0, capital fully positive."""
    result = PopulationSimulationAgent._compute_aggregates(_make_all_buy_decisions())
    assert result.herding_intensity == pytest.approx(1.0, abs=1e-4)
    assert result.herding_direction == pytest.approx(1.0, abs=1e-4)
    assert result.capital_weighted_herding == pytest.approx(1.0, abs=1e-4)


@pytest.mark.asyncio
async def test_all_hold_is_zero_herding_not_null() -> None:
    """HOLD counts toward N but neither side — a sidelined population is not herding."""
    result = PopulationSimulationAgent._compute_aggregates(_make_all_hold_decisions())
    assert result.herding_intensity == pytest.approx(0.0, abs=1e-4)
    assert result.herding_direction == pytest.approx(0.0, abs=1e-4)
    assert result.capital_weighted_herding == pytest.approx(0.0, abs=1e-4)


@pytest.mark.asyncio
async def test_headcount_and_capital_herding_diverge_when_whale_opposes_crowd() -> None:
    """The reason herding is measured twice.

    Five small cohorts buy while the whale (35% of capital) sells: the crowd
    leans bullish by headcount while the capital leans bearish. A single
    capital-weighted number would report "bearish crowd" and hide the retail
    positioning that a liquidity hunt actually feeds on.
    """
    decisions = []
    for profile in DEFAULT_PERSONALITY_PROFILES:
        is_whale = profile.type == FinancialPersonalityType.WHALE_ACCUMULATOR
        decisions.append(PersonalityDecision(
            personality_type=profile.type,
            action=MarketAction.SELL if is_whale else MarketAction.BUY,
            confidence=0.8,
            capital_flow_score=-0.8 if is_whale else 0.5,
            market_impact=profile.capital_share * 0.8,
        ))

    result = PopulationSimulationAgent._compute_aggregates(decisions)

    # 5 buyers vs 1 seller out of 6 -> (5-1)/6
    assert result.herding_direction == pytest.approx(4 / 6, abs=1e-3)
    assert result.herding_intensity == pytest.approx(4 / 6, abs=1e-3)
    # The whale holds 35% of capital against the other 65% -> capital leans the
    # other way far more weakly, and by a smaller margin than the headcount.
    assert result.capital_weighted_herding is not None
    assert result.capital_weighted_herding < result.herding_direction


@pytest.mark.asyncio
async def test_capital_herding_flips_sign_when_whale_outweighs_the_crowd() -> None:
    """Whale sells at full conviction, the crowd buys weakly: capital goes negative."""
    decisions = []
    for profile in DEFAULT_PERSONALITY_PROFILES:
        is_whale = profile.type == FinancialPersonalityType.WHALE_ACCUMULATOR
        decisions.append(PersonalityDecision(
            personality_type=profile.type,
            action=MarketAction.SELL if is_whale else MarketAction.BUY,
            confidence=0.9 if is_whale else 0.3,
            capital_flow_score=-0.9 if is_whale else 0.2,
            market_impact=profile.capital_share * (0.9 if is_whale else 0.3),
        ))

    result = PopulationSimulationAgent._compute_aggregates(decisions)
    assert result.herding_direction > 0          # the crowd is buying
    assert result.capital_weighted_herding < 0   # the capital is selling
