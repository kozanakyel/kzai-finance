"""The two word-only services (plan 019 stages 5–6): talk and reflect — free tier, fake model.

Both parse, ground every number against the input, and never place an order. A group
message with an invented number is an error (nothing stored); a belief without a fact
behind it is dropped, a failed call raises for the chain to skip.
"""
from __future__ import annotations

import json

import pytest

from ai.config.ai_settings import LLMModelServiceConfig
from ai.prompts.simulation.persona_stack import REFLECT_INPUT_BLOCKS, TALK_INPUT_BLOCKS, build_reflect_user_prompt, build_talk_user_prompt
from ai.services.simulation.persona_reflect_service import PersonaReflectService
from ai.services.simulation.persona_talk_service import PersonaTalkService
from core.exceptions.errors import ExternalAPIError
from tests.unit_tests.crowd.test_decide_agent import _FakeLLM

pytestmark = pytest.mark.free


def _cfg(*replies) -> LLMModelServiceConfig:
    return LLMModelServiceConfig(service=_FakeLLM(*replies), system_prompt="", model="gpt-5-mini", max_tokens=100,
                                 response_format={"type": "json_object"}, reasoning_effort="low")


TALK = {
    "me": {"code": "FOMO-03", "archetype": "fomo_trader", "subtype": "feed_leader"},
    "group": {"name": "fomo-chat", "members": ["FOMO-01", "FOMO-03"]},
    "thread": [{"from": "FOMO-01", "text": "green again", "when": "today"}],
    "my_decision_today": {"action": "BUY", "read": "bullish", "read_note": "", "journal": "added at 68130"},
    "market": {"close": 68130.37, "price_change_24h_pct": 2.4, "rsi": 61.2},
}


async def test_talk_prompt_blocks_and_a_grounded_message_goes_through() -> None:
    prompt = build_talk_user_prompt(TALK)
    assert list(json.loads(prompt)) == list(TALK_INPUT_BLOCKS)
    svc = PersonaTalkService(_cfg(json.dumps({"text": "Up 2.4% and RSI 61.2 — not chasing tonight.", "cites": [{"field": "market.rsi"}]})), "STACK")
    reply = await svc.execute(prompt)
    assert reply.text.startswith("Up 2.4%") and reply.cites == [{"field": "market.rsi"}]
    assert svc.config.service.calls[0]["system_prompt"] == "STACK" and svc.last_usage()["input_tokens"] == 1000


async def test_talk_drops_an_invented_number_and_a_dead_model_raises() -> None:
    with pytest.raises(ExternalAPIError, match="number 70000 is not in the input"):
        await PersonaTalkService(_cfg(json.dumps({"text": "70000 by Friday."})), "S").execute(build_talk_user_prompt(TALK))
    with pytest.raises(ExternalAPIError, match="boom"):
        await PersonaTalkService(_cfg(RuntimeError("boom")), "S").execute(build_talk_user_prompt(TALK))


REFLECT = {
    "me": {"code": "CAUT-04", "archetype": "cautious_investor", "subtype": "regulatory_worrier"},
    "my_experience": ["In the last 30 days I traded 2 times (0 buys, 2 sells) and sat still 18 days.",
                      "2 of my 2 sells were below my sale price 7 days later."],
    "my_beliefs": ["Trimming on Fed fear cost me."],
    "my_journal": ["sold 6% on the suit"],
    "week": {"date": "2026-10-11", "close": 68130.37, "price_change_7d_pct": -1.8},
}


async def test_reflect_keeps_only_beliefs_written_from_a_fact_and_pairs_them_in_order() -> None:
    prompt = build_reflect_user_prompt(REFLECT)
    assert list(json.loads(prompt)) == list(REFLECT_INPUT_BLOCKS)
    answer = {
        "beliefs": ["Both my sells were right; I trim when a filing lands.", "Bitcoin goes to 100000 next year.",
                    "I traded 2 times and that is enough.", "fourth belief, no fact"],
        "from_facts": ["2 of my 2 sells were below my sale price 7 days later.", "the vibes",
                       "In the last 30 days I traded 2 times (0 buys, 2 sells) and sat still 18 days."],
        "note": "A quiet week; I did little and lost nothing.",
    }
    reply = await PersonaReflectService(_cfg(json.dumps(answer)), "STACK").execute(prompt)
    assert [b.text for b in reply.beliefs] == ["Both my sells were right; I trim when a filing lands.", "I traded 2 times and that is enough."]
    assert reply.beliefs[0].from_fact == REFLECT["my_experience"][1] and reply.note.startswith("A quiet week")
    # An invented number inside an otherwise cited belief is dropped too.
    bad = {"beliefs": ["I will take 45% off after any 10% rally."], "from_facts": [REFLECT["my_experience"][0]]}
    assert (await PersonaReflectService(_cfg(json.dumps(bad)), "S").execute(prompt)).beliefs == []
    with pytest.raises(ExternalAPIError):
        await PersonaReflectService(_cfg("not json at all {"), "S").execute(prompt)
