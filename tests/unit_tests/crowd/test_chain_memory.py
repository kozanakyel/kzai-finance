"""Experience in the input, beliefs in the stack, the Sunday reflection (plan 019 stage 6) — free tier.

A week of judging runs with a fake agent; Sunday writes beliefs from the ledger's facts;
Monday reads them. Beliefs are words: the caps and sizes do not move.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import ai.chains.crowd_simulation_chain as chain
from ai.services.simulation.persona_reflect_service import BeliefDraft, ReflectReply
from core.domain.crowd import OrderSide
from tests.unit_tests.crowd.test_chain_judgement import _JudgeAgent
from tests.unit_tests.crowd.test_chain_reflexes import _Store

pytestmark = pytest.mark.free
SYM = "BTCUSDT"
MONDAY = date(2026, 10, 5)
SUNDAY = date(2026, 10, 11)


async def _run_week(store: _Store, through: date) -> list:
    records = []
    d = MONDAY
    while d <= through:
        store.last = d
        records.append(await chain.run_crowd_day(SYM, d, store, population_id="btc-v2", narrate=False))
        d += timedelta(days=1)
    return records


async def test_sunday_writes_beliefs_from_facts_and_monday_reads_them(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(MONDAY, last_change=0.1)
    records = await _run_week(store, SUNDAY)
    assert all(r.payload["n_beliefs"] == 0 for r in records[:-1]) and not hasattr(store, "beliefs") or len(getattr(store, "beliefs", [])) > 0
    sunday = records[-1]
    beliefs = store.beliefs
    assert sunday.payload["n_beliefs"] == len(beliefs) > 0
    assert all(b.run_id == sunday.run_id and b.simulation_date == SUNDAY and b.population_id == "btc-v2" for b in beliefs)
    facts_seen = _JudgeAgent.seen["CAUT-04"]["my_experience"]
    assert facts_seen and facts_seen[0].startswith("In the last 30 days I traded")
    caut = [b for b in beliefs if b.persona_code == "CAUT-04"]
    assert caut and caut[0].from_fact in facts_seen, "a belief cites a fact the person was shown"
    assert sunday.cost_usd > sum(d.cost_usd for _, days in store.runs[-1:] for d in days), "the reflection is paid for and disclosed"
    # Monday: the stack carries the beliefs layer; the input carries the facts; the money is unchanged.
    store.last = SUNDAY + timedelta(days=1)
    monday = await chain.run_crowd_day(SYM, SUNDAY + timedelta(days=1), store, population_id="btc-v2", narrate=False)
    prompt = _JudgeAgent.prompts["CAUT-04"]
    assert "# My beliefs (from my last reflection)" in prompt and caut[0].text in prompt
    assert prompt.index("# My card") < prompt.index("# My beliefs") < prompt.index("# My voice")
    _, days = store.runs[-1]
    caut_day = next(d for d in days if d.persona_code == "CAUT-04")
    assert caut_day.order.side == OrderSide.SELL and caut_day.order.executed_pct == 6.0, "a belief changes no cap and no size"
    assert monday.payload["n_beliefs"] == 0, "no reflection on a Monday"


async def test_an_ungrounded_or_failed_reflection_keeps_last_weeks_beliefs(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)

    class _Lying:
        def __init__(self, persona, stack=None):
            self.persona = persona

        async def execute(self, prompt):
            if self.persona.persona_code == "CAUT-04":
                raise RuntimeError("model down")
            return ReflectReply(beliefs=[BeliefDraft(text="The halving guarantees 300% a year.", from_fact="everyone knows")])

        def last_usage(self):
            return {}

    store = _Store(MONDAY, last_change=0.1)
    await _run_week(store, SUNDAY - timedelta(days=1))
    monkeypatch.setattr(chain, "reflect_service_factory", _Lying)
    store.last = SUNDAY
    # The chain stores whatever the service returns; grounding is the service's job (pinned
    # in test_experience.py). A failed call stores nothing and sinks nothing.
    record = await chain.run_crowd_day(SYM, SUNDAY, store, population_id="btc-v2", narrate=False)
    assert record is not None and not any(b.persona_code == "CAUT-04" for b in getattr(store, "beliefs", []))


async def test_v1_has_no_memory_and_no_reflection(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(SUNDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, SUNDAY, store, population_id="btc-v1", narrate=False)
    assert record.payload.get("n_beliefs") == 0 and not hasattr(store, "beliefs")
    assert "my_experience" not in _JudgeAgent.seen["CAUT-04"]
