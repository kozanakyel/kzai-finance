"""Unit tests for FinancialPersonalityAgent — mocked LLM."""
from __future__ import annotations

import json
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from ai.agents.simulation.financial_personality_agent import FinancialPersonalityAgent
from ai.config.ai_settings import LLMModelServiceConfig
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.simulation_context import SimulationContext
from core.llm import IChatCompletionModel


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
        news_headlines=["BTC ETF inflows surge", "Fed holds rates", "BTC breaks resistance"],
        ml_prediction="UP",
        ml_confidence=0.72,
    )


def _make_mock_config(response_json: dict) -> LLMModelServiceConfig:
    # spec= matters: FinancialPersonalityAgent rebuilds a real
    # LLMModelServiceConfig, whose `service` field is validated as an
    # IChatCompletionModel. A bare MagicMock fails that check.
    mock_service = MagicMock(spec=IChatCompletionModel)
    mock_service.create_chat_completion = AsyncMock(
        return_value=json.dumps(response_json, ensure_ascii=False)
    )
    config = MagicMock(spec=LLMModelServiceConfig)
    config.service = mock_service
    config.system_prompt = "test"
    config.model = "gpt-5-mini"
    config.max_tokens = 1000
    config.response_format = {"type": "json_object"}
    return config


@pytest.mark.asyncio
async def test_returns_personality_decision_for_fomo_trader() -> None:
    profile = next(p for p in DEFAULT_PERSONALITY_PROFILES
                   if p.type == FinancialPersonalityType.FOMO_TRADER)
    mock_response = {
        "personality_type": "fomo_trader",
        "action": "BUY",
        "confidence": 0.82,
        "capital_flow_score": 0.70,
        "time_horizon": "short_term",
        "risk_level": "high",
        "reasoning": "Strong momentum and positive sentiment.",
    }
    agent = FinancialPersonalityAgent(profile=profile, config=_make_mock_config(mock_response))
    decision = await agent.run(_make_context())
    assert isinstance(decision, PersonalityDecision)
    assert decision.action == MarketAction.BUY
    assert decision.personality_type == FinancialPersonalityType.FOMO_TRADER
    assert decision.confidence == pytest.approx(0.82)


@pytest.mark.asyncio
async def test_market_impact_computed_correctly() -> None:
    profile = next(p for p in DEFAULT_PERSONALITY_PROFILES
                   if p.type == FinancialPersonalityType.FOMO_TRADER)
    mock_response = {
        "personality_type": "fomo_trader",
        "action": "BUY",
        "confidence": 0.80,
        "capital_flow_score": 0.5,
        "time_horizon": "short_term",
        "risk_level": "high",
        "reasoning": "...",
    }
    agent = FinancialPersonalityAgent(profile=profile, config=_make_mock_config(mock_response))
    decision = await agent.run(_make_context())
    # capital_share x confidence — population_share is NOT a factor, it would
    # double-count cohort size (capital_share already sums to 1.0 across archetypes).
    expected_impact = 0.10 * 0.80
    assert decision.market_impact == pytest.approx(expected_impact, abs=1e-6)
    assert decision.market_impact != pytest.approx(
        profile.population_share * profile.capital_share * 0.80, abs=1e-6
    )


@pytest.mark.asyncio
async def test_returns_hold_fallback_on_llm_error() -> None:
    profile = next(p for p in DEFAULT_PERSONALITY_PROFILES
                   if p.type == FinancialPersonalityType.CAUTIOUS_INVESTOR)
    # spec= matters: FinancialPersonalityAgent rebuilds a real
    # LLMModelServiceConfig, whose `service` field is validated as an
    # IChatCompletionModel. A bare MagicMock fails that check.
    mock_service = MagicMock(spec=IChatCompletionModel)
    mock_service.create_chat_completion = AsyncMock(side_effect=RuntimeError("API error"))
    config = MagicMock(spec=LLMModelServiceConfig)
    config.service = mock_service
    config.system_prompt = "test"
    config.model = "gpt-5-mini"
    config.max_tokens = 1000
    config.response_format = {"type": "json_object"}
    agent = FinancialPersonalityAgent(profile=profile, config=config)
    decision = await agent.run(_make_context())
    assert decision.action == MarketAction.HOLD
    assert decision.confidence == pytest.approx(0.0)
    assert decision.market_impact == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_all_6_personality_types_have_prompts() -> None:
    from ai.prompts.simulation.personality_prompts import PERSONALITY_SYSTEM_PROMPTS
    for profile in DEFAULT_PERSONALITY_PROFILES:
        assert profile.type.value in PERSONALITY_SYSTEM_PROMPTS, \
            f"Missing system prompt for {profile.type.value}"
