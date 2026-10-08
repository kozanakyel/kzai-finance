"""Persona service parsing and agent fallback (plan 015) — free tier, mocked LLM."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from ai.agents.simulation.persona_agent import PersonaAgent
from ai.config.ai_settings import LLMModelServiceConfig
from ai.prompts.simulation.persona_prompts import (
    PERSONA_INPUT_BLOCKS,
    PERSONA_SYSTEM_PROMPTS,
    build_persona_user_prompt,
)
from ai.services.simulation.persona_decision_service import (
    PersonaDecisionService,
    extract_json_object,
)
from core.domain.crowd import OrderSide, Persona
from core.exceptions.errors import ExternalAPIError
from core.llm.interfaces import IChatCompletionModel


class _FakeLLM(IChatCompletionModel):
    """Hermetic stand-in: records the kwargs it was called with, returns a canned reply."""

    def __init__(self, reply: str, usage: dict | None = None) -> None:
        self.reply = reply
        self.usage = usage or {"input_tokens": 1800, "output_tokens": 300}
        self.calls: list[dict[str, Any]] = []

    async def create_chat_completion(self, **kwargs: Any) -> str:
        self.calls.append(kwargs)
        return self.reply

    async def stream_chat_completion(self, *a, **k):  # pragma: no cover - unused
        yield self.reply

    def get_last_usage(self) -> dict:
        return self.usage


def _persona() -> Persona:
    return Persona(
        population_id="t", persona_code="SPEC-01", symbol="BTCUSDT", archetype="speculator",
        model_provider="openai", model="gpt-5-nano", reasoning_effort="low", initial_cash_usd=1000,
    )


def _service(reply: str, usage: dict | None = None) -> PersonaDecisionService:
    svc = _FakeLLM(reply, usage)
    cfg = LLMModelServiceConfig(service=svc, system_prompt="", model="gpt-5-nano", max_tokens=100,
                                response_format={"type": "json_object"}, reasoning_effort="low")
    return PersonaDecisionService(cfg, PERSONA_SYSTEM_PROMPTS["speculator"])


def test_user_prompt_keeps_the_seven_blocks_in_order_and_nulls_missing_ones() -> None:
    prompt = build_persona_user_prompt({"me": {"code": "X"}, "wallet": {"cash_usd": 1}})
    assert prompt.startswith('{"me"')
    for block in PERSONA_INPUT_BLOCKS:
        assert f'"{block}"' in prompt
    assert '"social": null' in prompt


async def test_service_parses_and_clamps() -> None:
    svc = _service('{"persona_code":"SPEC-01","trigger":"breakout","action":"buy","size_pct":140,"confidence":1.7,"journal":"go"}')
    d = await svc.execute("{}")
    assert d.action == OrderSide.BUY
    assert d.size_pct == 100.0
    assert d.confidence == 1.0
    assert d.trigger == "breakout"
    assert svc.config.service.calls[-1]["reasoning_effort"] == "low"


async def test_hold_forces_zero_size_and_text_answers_are_extracted() -> None:
    svc = _service('Sure, here is my answer:\n```json\n{"trigger":"none","action":"HOLD","size_pct":30,"confidence":0.4,"journal":"wait"}\n```')
    d = await svc.execute("{}")
    assert d.action == OrderSide.HOLD and d.size_pct == 0.0
    assert extract_json_object("x {\"a\":1} y") == '{"a":1}'


async def test_service_raises_on_garbage() -> None:
    with pytest.raises(ExternalAPIError):
        await _service("not json at all").execute("{}")
    with pytest.raises(ExternalAPIError):
        await _service('{"action":"SHORT"}').execute("{}")


async def test_agent_never_raises_and_records_fallback_and_cost() -> None:
    ok = PersonaAgent(_persona(), service=_service('{"trigger":"breakout","action":"BUY","size_pct":50,"confidence":0.8,"journal":"in"}'))
    res = await ok.run({"me": {"code": "SPEC-01"}})
    assert res.decision.action == OrderSide.BUY and not res.decision.is_fallback
    assert res.tokens_in == 1800 and res.cost_usd > 0
    assert len(res.input_hash) == 64

    broken = _service("garbage")
    agent = PersonaAgent(_persona(), service=broken)
    res = await agent.run({"me": {"code": "SPEC-01"}})
    assert res.decision.is_fallback is True
    assert res.decision.action == OrderSide.HOLD
    assert res.cost_usd == 0.0


async def test_a_removed_provider_is_a_flagged_hold_not_a_crash() -> None:
    """btc-v1 rows still name groq (removed 2026-10-08): the person holds, the day runs."""
    gone = _persona().model_copy(update={"model_provider": "groq", "model": "openai/gpt-oss-20b"})
    agent = PersonaAgent(gone)
    res = await agent.run({"me": {"code": "SPEC-01"}})
    await agent.aclose()
    assert res.decision.action == OrderSide.HOLD and res.decision.is_fallback is True
    assert "unknown persona model provider" in res.decision.fallback_reason
    assert res.tokens_in == 0 and res.cost_usd == 0.0


def test_every_prompt_names_its_triggers_output_fields_and_priority() -> None:
    for archetype, prompt in PERSONA_SYSTEM_PROMPTS.items():
        assert "TRIGGERS (in priority order" in prompt, archetype
        assert "EXAMPLES" in prompt and prompt.count('"action":"HOLD"') >= 1, archetype
        assert prompt.count('"action":"BUY"') >= 1 and prompt.count('"action":"SELL"') >= 1, archetype
        for field in ("trigger", "action", "size_pct", "confidence", "journal"):
            assert f'"{field}"' in prompt, (archetype, field)
        assert "CAPS:" in prompt


def test_fomo_chase_needs_a_price_move_and_the_cohort_can_take_profit() -> None:
    from ai.config.crowd_config import TRIGGER_TRAIT_KEYS

    prompt = PERSONA_SYSTEM_PROMPTS["fomo_trader"]
    # 2026-09-18..27: trader mood alone fired a buy every day until the cash ran out
    assert "OR sentiment.trader > +0.4" not in prompt
    assert "(sentiment.trader > me.chase_sentiment AND market.price_change_24h_pct > me.chase_min_move_pct)" in prompt
    assert '"take_profit"' in prompt and '"trigger":"take_profit","action":"SELL"' in prompt
    assert prompt.index('"take_profit"') < prompt.index('"momentum_chase"')
    for key in TRIGGER_TRAIT_KEYS:
        assert f"me.{key}" in prompt, key
