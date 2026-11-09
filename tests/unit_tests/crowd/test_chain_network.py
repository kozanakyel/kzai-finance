"""A follow change in a real day: proposed, ruled on, stored, read back — free tier.

Canned talk and reflect (``conftest.py``), fake decisions; the population is crowd-v3."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import app.crowd.chain as chain
from app.finance.models import OrderSide
from app.people.agent import PersonaCallResult
from app.people.models import FollowChange, PersonaDecision
from tests.unit_tests.crowd.test_chain_reflexes import _Store

pytestmark = pytest.mark.free


class _RelStore(_Store):
    async def append_persona_relations(self, relations):
        self.relations = getattr(self, "relations", []) + list(relations)

    async def fetch_persona_relations(self, population_id, symbol, end_date):
        return [r for r in getattr(self, "relations", []) if r.simulation_date <= end_date]


def _agent_factory(seen: dict):
    class _Agent:
        def __init__(self, persona, **kwargs) -> None:
            self.persona = persona

        async def run(self, payload):
            code = self.persona.persona_code
            seen.setdefault(code, []).append(payload)
            decision = PersonaDecision(trigger="judgement", action=OrderSide.HOLD, size_pct=0, journal="j")
            if code == "FOMO-01":
                decision = decision.model_copy(update={
                    "unfollow": FollowChange(code="FOMO-03", why="his calls lost me money"),
                    "follow": FollowChange(code="WHALE-02", why="never seen him, should be refused"),
                })
            return PersonaCallResult(decision, "h", 0.0, 0, 0, 0.0)

        async def aclose(self) -> None:
            return None

    return _Agent


async def test_a_change_is_stored_and_read_back_the_next_day(monkeypatch):
    seen: dict = {}
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory(seen))
    first = date(2026, 10, 6)
    store = _RelStore(first + timedelta(days=1))
    record = await chain.run_crowd_day("BTCUSDT", first, store, population_id="crowd-v3", narrate=False)
    assert [(r.persona_code, r.kind, r.other_code) for r in store.relations] == [("FOMO-01", "unfollow", "FOMO-03")]
    assert store.relations[0].run_id == record.run_id and store.relations[0].population_id == "crowd-v3"
    assert any(r["code"] == "FOMO-01" and "WHALE-02" in r["note"] for r in record.payload["relations_refused"])
    assert "FOMO-03" in [f["code"] for f in seen["FOMO-01"][0]["me"]["follows"]]

    await chain.run_crowd_day("BTCUSDT", first + timedelta(days=1), store, population_id="crowd-v3", narrate=False)
    assert "FOMO-03" not in [f["code"] for f in seen["FOMO-01"][-1]["me"]["follows"]]
    assert all("track" in f for f in seen["FOMO-02"][-1]["me"]["follows"])
    assert seen["FOMO-01"][-1]["my_journal"] == ["2026-10-06: j"], "dated journal lines from my own days (the last 14)"


class _MemoryStore(_RelStore):
    async def append_person_memories(self, memories):
        self.memories = getattr(self, "memories", []) + list(memories)

    async def fetch_person_memories(self, population_id, symbol, end_date):
        return [m for m in getattr(self, "memories", []) if m.period_end <= end_date]


async def test_the_last_day_of_a_month_writes_each_persons_month(monkeypatch):
    seen: dict = {}
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory(seen))
    last = date(2026, 10, 31)
    store = _MemoryStore(last)
    await chain.run_crowd_day("BTCUSDT", last, store, population_id="crowd-v3", narrate=False)
    months = [m for m in store.memories if m.kind == "month"]
    assert months and all(m.period_start == date(2026, 10, 1) and m.period_end == last for m in months)
    assert {m.persona_code for m in months} == {code for code in seen}, "everyone who decided that day wrote a month"
    nov = date(2026, 11, 1)
    store.last = nov
    await chain.run_crowd_day("BTCUSDT", nov, store, population_id="crowd-v3", narrate=False)
    assert not [m for m in store.memories if m.kind == "month" and m.period_end == nov], "only the last day writes a month"
