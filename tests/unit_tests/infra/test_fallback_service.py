"""Claude first, one more Claude try, then DeepSeek Flash — free tier, fake services."""
from __future__ import annotations

from typing import Any

import anthropic
import httpx
import pytest

from app.config.pricing import estimate_cost_usd
from app.infra.llm.anthropic_service import RAW_CONTENT_KEY
from app.infra.llm.fallback_service import ClaudeWithBackup
from app.infra.llm.interfaces import ToolTurn
from app.infra.services.tracing import provider_of
from app.shared.errors import ExternalAPIError

pytestmark = pytest.mark.free

_REQ = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def _rate_limited() -> Exception:
    return anthropic.RateLimitError("429", response=httpx.Response(429, request=_REQ), body=None)


class _Fake:
    """Answers or raises from a script, one entry per call; records what it was sent."""

    def __init__(self, script: list[Any], name: str) -> None:
        self.script, self.name, self.calls = list(script), name, []
        self.default_model = "claude-haiku-5-5"

    async def _next(self, **sent: Any) -> Any:
        self.calls.append(sent)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    async def create_chat_completion(self, system_prompt, user_prompt, **kw):
        return await self._next(**kw)

    async def create_tool_turn(self, messages, tools, **kw):
        return await self._next(messages=messages, **kw)

    def get_last_usage(self):
        return {"input_tokens": 10, "output_tokens": 2, "who": self.name}


def _wrapper(claude: list[Any], deepseek: list[Any]) -> tuple[ClaudeWithBackup, _Fake, _Fake]:
    primary, backup = _Fake(claude, "claude"), _Fake(deepseek, "deepseek")
    return ClaudeWithBackup(primary=primary, backup=backup, pause_s=0), primary, backup


async def test_claude_answers_and_deepseek_is_never_called():
    svc, _primary, backup = _wrapper(["ok"], [])
    assert await svc.create_chat_completion("s", "u", model="claude-haiku-5-5") == "ok"
    assert svc.answered_model == "anthropic:claude-haiku-5-5" and not svc.answered_by_backup
    assert backup.calls == [] and provider_of(svc) == "anthropic"


async def test_one_passing_failure_is_retried_on_claude():
    svc, primary, backup = _wrapper([_rate_limited(), "second try"], [])
    assert await svc.create_chat_completion("s", "u", model="claude-haiku-5-5") == "second try"
    assert len(primary.calls) == 2 and backup.calls == []


async def test_two_passing_failures_go_to_deepseek_flash():
    svc, _primary, backup = _wrapper([_rate_limited(), _rate_limited()], ["from deepseek"])
    out = await svc.create_chat_completion("s", "u", model="claude-sonnet-5-5", max_tokens=10_000)
    assert out == "from deepseek"
    assert backup.calls[0]["model"] == "deepseek-flash" and backup.calls[0]["max_tokens"] == 10_000
    assert svc.answered_model == "deepseek:deepseek-flash" and svc.answered_by_backup
    assert provider_of(svc) == "deepseek" and svc.get_last_usage()["who"] == "deepseek"
    assert estimate_cost_usd(svc.answered_model, 1_000_000, 0) > 0


async def test_a_refusal_is_not_hidden_by_the_backup():
    svc, primary, backup = _wrapper([ExternalAPIError("declined")], ["never"])
    with pytest.raises(ExternalAPIError):
        await svc.create_chat_completion("s", "u")
    assert len(primary.calls) == 1 and backup.calls == []


async def test_a_tool_loop_that_moved_to_deepseek_stays_there_until_the_next_loop():
    first = ToolTurn(content="", tool_calls=[{"id": "c1", "name": "t", "arguments": {}}])
    svc, primary, backup = _wrapper([_rate_limited(), _rate_limited(), first],
                                    [ToolTurn(content="a"), ToolTurn(content="b")])
    start = [{"role": "user", "content": "go"}]
    assert (await svc.create_tool_turn(start, [])).content == "a"
    mid = start + [{"role": "assistant", "content": "", RAW_CONTENT_KEY: ["claude blocks"]},
                   {"role": "tool", "tool_call_id": "c1", "content": "x"}]
    assert (await svc.create_tool_turn(mid, [])).content == "b"
    assert all(RAW_CONTENT_KEY not in m for m in backup.calls[1]["messages"])
    assert len(primary.calls) == 2                  # the second turn did not go back to Claude
    assert (await svc.create_tool_turn(start, [])) is first   # a new loop starts on Claude
    assert svc.answered_model.startswith("anthropic:")


async def test_a_person_answered_by_deepseek_is_stamped_and_priced_as_deepseek():
    from types import SimpleNamespace

    from app.finance.models import OrderSide
    from app.people.agent import PersonaAgent
    from app.people.models import Persona, PersonaDecision

    svc, _primary, _backup = _wrapper([_rate_limited(), _rate_limited()], ["{}"])

    class _Decide:
        config = SimpleNamespace(service=svc)

        async def execute(self, prompt: str) -> PersonaDecision:
            await svc.create_chat_completion("s", prompt)
            return PersonaDecision(trigger="judgement", action=OrderSide.HOLD, size_pct=0.0, confidence=0.5, journal="j")

        def last_usage(self) -> dict:
            return {"input_tokens": 1_000_000, "output_tokens": 0}

    persona = Persona(population_id="p", persona_code="FOMO-08", archetype="fomo_trader", model_provider="anthropic",
                      model="claude-haiku-5-5", initial_cash_usd=1.0, home_path="x")
    result = await PersonaAgent(persona, service=_Decide())._run({})
    assert result.decision.answered_by == "deepseek:deepseek-flash"
    assert result.cost_usd == estimate_cost_usd("deepseek:deepseek-flash", 1_000_000, 0)
