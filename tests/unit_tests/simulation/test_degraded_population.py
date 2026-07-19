"""Regression tests for the 2026-07-19 empty-completion bug.

A personality agent's LLM call returned an empty string, `json.loads("")` raised
"Expecting value: line 1 column 1 (char 0)", the agent fell back to HOLD, and the
run reported a clean verdict that silently excluded one cohort's capital.

Three defences are pinned here:
  1. every LLM budget clears the reasoning-token floor (the root cause),
  2. an empty completion raises a self-explaining error instead of returning "",
  3. a fallback decision is flagged and disclosed in the result's warnings.
"""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock

import pytest

from ai.agents.simulation.financial_personality_agent import FinancialPersonalityAgent
from ai.agents.simulation.simulation_report_agent import SimulationReportAgent
from ai.config.ai_settings import AI_SETTINGS, MIN_COMPLETION_TOKENS
from ai.schemas.simulation.game_theory import GameTheoryEvaluation
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet, ScenarioType
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES


# ── 1. The root cause: token budgets ─────────────────────────────────────────

def _all_configs():
    return [
        (name, getattr(AI_SETTINGS, name))
        for name in dir(AI_SETTINGS)
        if name.endswith(("_CONFIG",))
    ]


def test_every_llm_budget_clears_the_reasoning_floor() -> None:
    """`max_completion_tokens` covers reasoning AND output on gpt-5 models.

    The personality agents were budgeted 1000 while a measured call spends ~1044,
    so the model regularly exhausted the allowance while still thinking and emitted
    nothing at all. Any config that drops below the floor reintroduces that bug.
    """
    for name, config in _all_configs():
        assert config.max_tokens >= MIN_COMPLETION_TOKENS, (
            f"{name} budgets {config.max_tokens} tokens, below the "
            f"{MIN_COMPLETION_TOKENS} reasoning floor"
        )


def test_personality_config_requests_json_and_cannot_be_fenced() -> None:
    """JSON mode is on, so a markdown-fenced reply is not a possible failure mode.

    Worth pinning: it rules out the 'strip the ```json fences' theory, which would
    have been dead code that masked the real truncation.
    """
    assert AI_SETTINGS.PERSONALITY_AGENT_CONFIG.response_format == {"type": "json_object"}


# ── 2. An empty completion must not look like a result ───────────────────────

@pytest.mark.asyncio
async def test_empty_completion_raises_a_self_explaining_error() -> None:
    from core.exceptions.errors import ExternalAPIError
    from infra.llm.openai_service import OpenAIService

    class _Choice:
        finish_reason = "length"
        message = type("M", (), {"content": ""})()

    class _Response:
        choices = [_Choice()]
        usage = {"completion_tokens": 1000, "completion_tokens_details": {"reasoning_tokens": 1000}}

    service = OpenAIService(client=AsyncMock())
    service.client.chat.completions.create = AsyncMock(return_value=_Response())

    with pytest.raises(ExternalAPIError) as exc_info:
        await service.create_chat_completion(
            system_prompt="s", user_prompt="u", model="gpt-5-mini", max_tokens=1000,
        )

    message = str(exc_info.value)
    assert "finish_reason=length" in message
    assert "max_completion_tokens=1000" in message
    assert "reasoning_tokens=1000" in message
    assert "raise max_tokens" in message


def test_reasoning_tokens_are_read_from_the_chat_completions_field() -> None:
    """Chat completions name it `completion_tokens_details`, not `output_tokens_details`.

    Reading only the latter left `reasoning_tokens` permanently None on this path —
    blanking the one number that explains an empty response.
    """
    from infra.llm.openai_service import OpenAIService

    usage = OpenAIService._normalize_usage(
        {"completion_tokens": 844, "completion_tokens_details": {"reasoning_tokens": 720}}
    )
    assert usage["reasoning_tokens"] == 720
    assert usage["output_tokens"] == 844


# ── 3. A fallback must be visible ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agent_flags_its_fallback_decision() -> None:
    profile = DEFAULT_PERSONALITY_PROFILES[0]
    agent = FinancialPersonalityAgent(profile)
    agent._service.execute = AsyncMock(side_effect=RuntimeError("API down"))

    decision = await agent.run(
        SimulationContext(
            symbol="BTCUSDT",
            asset="Bitcoin",
            simulation_date=date(2026, 7, 19),
            latest_price=64572.0,
            price_change_24h_pct=-0.4,
            price_change_7d_pct=1.2,
            volatility=3.2,
            overall_sentiment=0.1,
        )
    )

    assert decision.is_fallback is True
    assert decision.action == MarketAction.HOLD
    assert decision.market_impact == 0.0


def test_a_real_hold_is_not_flagged_as_a_fallback() -> None:
    """The flag must separate 'chose to hold' from 'never answered'."""
    decision = PersonalityDecision(
        personality_type=FinancialPersonalityType.CAUTIOUS_INVESTOR,
        action=MarketAction.HOLD,
        confidence=0.42,
        capital_flow_score=0.0,
    )
    assert decision.is_fallback is False


def _decision(ptype, action=MarketAction.BUY, fallback=False) -> PersonalityDecision:
    return PersonalityDecision(
        personality_type=ptype,
        action=MarketAction.HOLD if fallback else action,
        confidence=0.0 if fallback else 0.8,
        capital_flow_score=0.0,
        market_impact=0.0 if fallback else 0.1,
        is_fallback=fallback,
    )


def _pressure(decisions) -> MarketPressureResult:
    return MarketPressureResult(
        total_buy_pressure=0.6, total_sell_pressure=0.2, total_hold_percentage=0.2,
        weighted_capital_flow=0.3, dominant_emotion="greed", net_market_bias="bullish",
        bias_strength=0.5, decisions=decisions,
    )


async def _run_report(pressure) -> list[str]:
    result = await SimulationReportAgent().run(
        context=SimulationContext(
            symbol="BTCUSDT", asset="Bitcoin", simulation_date=date(2026, 7, 19),
            latest_price=64572.0, price_change_24h_pct=-0.4, price_change_7d_pct=1.2,
            volatility=3.2, overall_sentiment=0.1,
        ),
        market_pressure=pressure,
        scenarios=OracleScenarioSet(dominant_scenario=ScenarioType.BASE, overall_confidence=0.5),
        game_theory=GameTheoryEvaluation(),
        market_maker=MarketMakerDecision(),
        warnings=["pre-existing warning"],
    )
    return result.warnings


@pytest.mark.asyncio
async def test_result_discloses_a_degraded_population() -> None:
    """The persisted run must admit that a cohort is missing from its aggregate."""
    decisions = [_decision(p.type) for p in DEFAULT_PERSONALITY_PROFILES]
    decisions[5] = _decision(DEFAULT_PERSONALITY_PROFILES[5].type, fallback=True)

    warnings = await _run_report(_pressure(decisions))

    assert "pre-existing warning" in warnings          # existing warnings survive
    degraded = [w for w in warnings if "Degraded population" in w]
    assert len(degraded) == 1
    assert "1 of 6" in degraded[0]
    assert DEFAULT_PERSONALITY_PROFILES[5].type.value in degraded[0]


@pytest.mark.asyncio
async def test_a_healthy_run_carries_no_degradation_warning() -> None:
    decisions = [_decision(p.type) for p in DEFAULT_PERSONALITY_PROFILES]
    warnings = await _run_report(_pressure(decisions))
    assert warnings == ["pre-existing warning"]
