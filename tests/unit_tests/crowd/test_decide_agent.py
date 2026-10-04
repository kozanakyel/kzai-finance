"""The decide service, the agent's repair turn and the judgement audit (plan 019 stage 3) — free tier."""
from __future__ import annotations

import json
from typing import Any

import pytest

from ai.agents.simulation.persona_agent import PersonaAgent
from ai.config.ai_settings import LLMModelServiceConfig
from ai.evaluation.checklist_audit import audit_decision
from ai.prompts.simulation.persona_stack import DECIDE_INPUT_BLOCKS, build_decide_user_prompt, build_repair_prompt
from ai.services.simulation.persona_decide_service import PersonaDecideService, UngroundedAnswer
from core.domain.crowd import OrderSide, Persona
from core.exceptions.errors import ExternalAPIError
from core.llm.interfaces import IChatCompletionModel
from tests.unit_tests.crowd.test_decision_validator import PAYLOAD, _answer

pytestmark = pytest.mark.free


class _FakeLLM(IChatCompletionModel):
    """Answers in order; records every call."""

    def __init__(self, *replies: str | Exception) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def create_chat_completion(self, **kwargs: Any) -> str:
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def stream_chat_completion(self, *a, **k):  # pragma: no cover
        yield ""

    def get_last_usage(self) -> dict:
        return {"input_tokens": 1000, "output_tokens": 200}


def _persona() -> Persona:
    return Persona(population_id="btc-v2", persona_code="CAUT-04", symbol="BTCUSDT", archetype="cautious_investor",
                   model_provider="openai", model="gpt-5-mini", reasoning_effort="low", initial_cash_usd=1000,
                   subtype="regulatory_worrier", home_path="btc-v2/CAUT-04")


def _service(*replies) -> PersonaDecideService:
    cfg = LLMModelServiceConfig(service=_FakeLLM(*replies), system_prompt="", model="gpt-5-mini", max_tokens=100,
                                response_format={"type": "json_object"}, reasoning_effort="low")
    return PersonaDecideService(cfg, "SYSTEM STACK")


def test_decide_prompt_has_ten_blocks_in_order_and_nulls_the_missing() -> None:
    prompt = build_decide_user_prompt({"me": {"code": "X"}, "wallet": {"cash_usd": 1}})
    assert prompt.startswith('{"me"')
    assert list(json.loads(prompt)) == list(DECIDE_INPUT_BLOCKS)
    assert '"feed": null' in prompt and '"tool_results": null' in prompt


async def test_service_validates_against_the_prompt_it_was_given_and_sizes_from_me() -> None:
    svc = _service(json.dumps(_answer()))
    d = await svc.execute(build_decide_user_prompt(PAYLOAD))
    assert d.action == OrderSide.SELL and d.size_pct == 12.0 and d.read == "bearish" and d.grounding_ok
    assert svc.config.service.calls[0]["system_prompt"] == "SYSTEM STACK"
    with pytest.raises(UngroundedAnswer) as exc:
        await _service(json.dumps(_answer(evidence=[{"source": "market.rsi", "value": 99}]))).execute(build_decide_user_prompt(PAYLOAD))
    assert "the input says 61.23" in str(exc.value) and exc.value.result.errors
    with pytest.raises(ExternalAPIError):
        await _service("not json").execute(build_decide_user_prompt(PAYLOAD))


async def test_agent_repairs_once_then_records_a_flagged_hold() -> None:
    bad = json.dumps(_answer(evidence=[{"source": "market.rsi", "value": 99}]))
    good = json.dumps(_answer())
    # Repaired on the second turn: tokens of both turns are counted.
    agent = PersonaAgent(_persona(), service=_service(bad, good), judgement=True)
    res = await agent.run(PAYLOAD)
    assert res.decision.action == OrderSide.SELL and not res.decision.is_fallback and res.n_turns == 2
    assert res.tokens_in == 2000 and res.tokens_out == 400 and res.cost_usd > 0
    repair = json.loads(agent._service.config.service.calls[1]["user_prompt"])
    assert repair["input"] == json.loads(build_decide_user_prompt(PAYLOAD))
    assert "the input says 61.23" in repair["what_could_not_be_checked"][0]
    # Still ungrounded after the repair: a flagged HOLD with the reason, never a silent one.
    agent = PersonaAgent(_persona(), service=_service(bad, bad), judgement=True)
    res = await agent.run(PAYLOAD)
    assert res.decision.is_fallback and res.decision.action == OrderSide.HOLD
    assert res.decision.fallback_reason.startswith("ungrounded: ") and res.decision.grounding_ok is False
    assert res.n_turns == 2 and res.tokens_in == 2000, "the paid turns are still counted"
    # A dead model is the old fallback, no repair.
    agent = PersonaAgent(_persona(), service=_service(RuntimeError("boom")), judgement=True)
    res = await agent.run(PAYLOAD)
    assert res.decision.is_fallback and not res.decision.fallback_reason.startswith("ungrounded") and res.tokens_in == 0


def test_repair_prompt_unwraps_to_the_same_input_for_validation() -> None:
    original = build_decide_user_prompt(PAYLOAD)
    repair = build_repair_prompt(original, '{"bad": 1}', ["quote is not in my_pages.x"])
    assert PersonaDecideService._payload_of(repair) == json.loads(original)
    assert PersonaDecideService._payload_of(original) == json.loads(original)


def test_judgement_rows_are_audited_on_the_action_alone() -> None:
    """Rule-reproducibility: a judgement decision names no trigger, so the rule table is
    compared on the action; a reflex row is not evaluated at all."""
    quiet = {"me": {"loss_tolerance_pct": 6.0}, "market": {"price_change_24h_pct": 0.1, "price_change_7d_pct": 0.4, "rsi": 55.0, "volatility": 3.0},
             "sentiment": {"overall": 0.0, "trader": 0.1, "fed": 0.0, "politics": 0.0},
             "wallet": {"cash_usd": 1000.0, "btc_units": 0.1, "unrealized_pnl_pct": 2.0, "regret_flag": False}, "my_pages": None}
    hold = audit_decision("CAUT-04", "cautious_investor", "m", quiet, "judgement", OrderSide.HOLD, False, True, True)
    sell = audit_decision("CAUT-04", "cautious_investor", "m", quiet, "judgement", OrderSide.SELL, False, True, True)
    assert hold.match is True and sell.match is False and hold.llm_trigger == "judgement"
    reflex = audit_decision("CAUT-04", "cautious_investor", "m", quiet, "stop_loss", OrderSide.SELL, False, True, True, order_source="reflex")
    assert reflex.match is None and reflex.order_source == "reflex"
