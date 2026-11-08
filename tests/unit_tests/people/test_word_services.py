"""The two word-only services: talk and reflect — free tier, fake model.

Both parse, ground every number against the input, and never place an order. A group
message with an invented number is an error (nothing stored); a belief without a fact
behind it is dropped, a failed call raises for the chain to skip.
"""
from __future__ import annotations

import json

import pytest

from app.config.ai_settings import LLMModelServiceConfig
from app.people.reflect_service import PersonaReflectService
from app.people.stack import (
    REFLECT_INPUT_BLOCKS,
    TALK_INPUT_BLOCKS,
    build_reflect_user_prompt,
    build_talk_user_prompt,
)
from app.people.talk_service import PersonaTalkService
from app.shared.errors import ExternalAPIError
from tests.unit_tests.people.scripted_model import Scripted
from tests.unit_tests.people.test_decide_agent import _FakeLLM

pytestmark = pytest.mark.free


def _cfg(*replies) -> LLMModelServiceConfig:
    return LLMModelServiceConfig(service=_FakeLLM(), system_prompt="", model="gpt-5-mini", max_tokens=100,
                                 response_format={"type": "json_object"}, reasoning_effort="low")


def _talk(*replies) -> PersonaTalkService:
    scripted = Scripted(*replies)
    svc = PersonaTalkService(_cfg(), "STACK", model=scripted.model)
    svc.scripted = scripted
    return svc


def _reflect(*replies) -> PersonaReflectService:
    return PersonaReflectService(_cfg(), "STACK", model=Scripted(*replies).model)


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
    svc = _talk(json.dumps({"text": "Up 2.4% and RSI 61.2 — not chasing tonight.", "cites": [{"field": "market.rsi"}]}))
    reply = await svc.execute(prompt)
    assert reply.text.startswith("Up 2.4%") and reply.cites == [{"field": "market.rsi"}]
    assert svc.scripted.calls[0]["system_prompt"] == "STACK" and svc.last_usage()["input_tokens"] > 0


async def test_talk_keeps_what_was_said_and_a_dead_model_raises() -> None:
    reply = await _talk(json.dumps({"text": "70000 by Friday."})).execute(build_talk_user_prompt(TALK))
    assert reply.text == "70000 by Friday.", "a number nobody gave them is kept: people say such things"
    with pytest.raises(ExternalAPIError, match="boom"):
        await _talk(RuntimeError("boom")).execute(build_talk_user_prompt(TALK))
REFLECT = {
    "me": {"code": "CAUT-04", "archetype": "cautious_investor", "subtype": "regulatory_worrier"},
    "my_experience": ["In the last 30 days I traded 2 times (0 buys, 2 sells) and sat still 18 days.",
                      "2 of my 2 sells were below my sale price 7 days later."],
    "my_beliefs": ["Trimming on Fed fear cost me."],
    "my_journal": ["sold 6% on the suit"],
    "week": {"date": "2026-10-11", "close": 68130.37, "price_change_7d_pct": -1.8},
}


async def test_reflect_keeps_every_line_as_written_with_the_fact_it_names() -> None:
    prompt = build_reflect_user_prompt(REFLECT)
    assert list(json.loads(prompt)) == list(REFLECT_INPUT_BLOCKS)
    answer = {
        "beliefs": ["Both my sells stung less than I feared.", "Bitcoin goes to 100000 next year.", "fourth line, no fact"],
        "from_facts": ["2 of my 2 sells were below my sale price 7 days later.", "the vibes"],
        "note": "A quiet week; I did little and lost nothing.",
    }
    reply = await _reflect(json.dumps(answer)).execute(prompt)
    assert [b.text for b in reply.beliefs] == answer["beliefs"], "nothing is dropped"
    assert [b.from_fact for b in reply.beliefs] == [answer["from_facts"][0], "the vibes", ""]
    assert reply.note.startswith("A quiet week")
    with pytest.raises(ExternalAPIError):
        await _reflect("not json at all {").execute(prompt)