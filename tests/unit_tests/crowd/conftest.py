"""Hermetic defaults for the crowd unit tests (free tier).

The chain's only paid steps are the persona calls (tests replace ``PersonaAgent``) and the
evening group round. This fixture replaces the talk and reflect services with canned replies
so a bare ``pytest`` never reaches a model, and wakes everyone so the money tests do not
depend on the attention draw. ``test_chain_talking.py`` and the stored-day replay put the
real draw back. Jev's "did you open the paper" answer is a certain yes, so nobody calls
OpenRouter and everyone reads their pages as before; ``test_paper_draw.py`` replaces it.
"""
from __future__ import annotations

import pytest

import app.crowd.chain as chain
import app.crowd.paper as paper
from app.people.reflect_service import BeliefDraft, ReflectReply
from app.people.talk_service import TalkReply
from app.society import rounds


class CannedTalk:
    def __init__(self, persona, stack=None) -> None:
        self.persona = persona

    async def execute(self, prompt: str) -> TalkReply:
        return TalkReply(text=f"{self.persona.persona_code}: evening take.")

    def last_usage(self) -> dict:
        return {"input_tokens": 100, "output_tokens": 20}


class CannedReflect:
    """One belief written from the person's first fact, verbatim."""

    def __init__(self, persona, stack=None) -> None:
        self.persona = persona

    async def execute(self, prompt: str) -> ReflectReply:
        import json

        facts = json.loads(prompt).get("my_experience") or []
        if not facts:
            return ReflectReply(beliefs=[], note="nothing to learn from yet")
        return ReflectReply(beliefs=[BeliefDraft(text=f"I will remember this: {facts[0]}", from_fact=facts[0])],
                            note=f"{self.persona.persona_code}: a week.")

    def last_usage(self) -> dict:
        return {"input_tokens": 300, "output_tokens": 60}


class CannedMonth:
    def __init__(self, persona, stack=None) -> None:
        self.persona = persona

    async def execute(self, prompt: str) -> str:
        return f"{self.persona.persona_code}: a month."

    def last_usage(self) -> dict:
        return {"input_tokens": 400, "output_tokens": 80}


@pytest.fixture(autouse=True)
def _hermetic_crowd(monkeypatch):
    monkeypatch.setattr(rounds, "month_service_factory", CannedMonth)

    async def canned_society_month(events, first, last, model=None):
        return (f"{len(events)} days the crowd talked about." if events else ""), 0.0

    monkeypatch.setattr(chain, "society_month", canned_society_month)
    monkeypatch.setattr(rounds, "talk_service_factory", CannedTalk)
    monkeypatch.setattr(rounds, "reflect_service_factory", CannedReflect)
    monkeypatch.setattr(chain, "looks_today", lambda *args, **kwargs: True)

    async def everyone_opens(state: str):
        return {"opened": {"yes": 1.0, "no": 0.0}}, 0.0

    monkeypatch.setattr(paper, "jev_paper", everyone_opens)
