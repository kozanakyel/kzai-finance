"""Hermetic defaults for the crowd unit tests (free tier).

The chain's only paid steps are the persona calls (tests replace ``PersonaAgent``) and,
since plan 019 stage 5, the evening group round. This fixture replaces the talk service
with a canned reply so a bare ``pytest`` never reaches a model, and wakes everyone so the
stage 1–4 pins do not depend on the attention draw. ``test_chain_talking.py`` overrides
both where attention and the evening round are the subject.
"""
from __future__ import annotations

import pytest

import ai.chains.crowd_simulation_chain as chain
from ai.services.simulation.persona_talk_service import TalkReply


class CannedTalk:
    def __init__(self, persona, stack=None) -> None:
        self.persona = persona

    async def execute(self, prompt: str) -> TalkReply:
        return TalkReply(text=f"{self.persona.persona_code}: evening take.")

    def last_usage(self) -> dict:
        return {"input_tokens": 100, "output_tokens": 20}


@pytest.fixture(autouse=True)
def _hermetic_crowd(monkeypatch):
    monkeypatch.setattr(chain, "talk_service_factory", CannedTalk)
    monkeypatch.setattr(chain, "looks_today", lambda *args, **kwargs: True)
