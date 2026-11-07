"""The crowd chain writes a checklist audit for every run — free tier.

``run_crowd_day`` runs end to end against an in-memory store with fake persona
agents, so no model is called and nothing is billed.
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

import pytest

import app.crowd.chain as chain
from app.crowd import audit
from app.crowd.checklist_audit import checklist_outcome
from app.crowd.population_builder import build_population
from app.finance.models import OrderSide
from app.market import market_day
from app.market.models import DailyPrice, DailySentiment
from app.people.agent import PersonaCallResult
from app.people.checklist_prompts import build_persona_user_prompt
from app.people.models import PersonaDecision

POP, SYM = "test-audit-pop", "BTCUSDT"
DAY = date(2026, 9, 20)


def _prices() -> list[DailyPrice]:
    """40 closes that drift up with a red last day, so some rules fire."""
    rows, close = [], 60_000.0
    for i in range(40, -1, -1):
        change = -1.0 if i == 0 else (1.5 if i % 2 else -0.8)
        close *= 1 + change / 100
        rows.append(DailyPrice(date=DAY - timedelta(days=i), open=close, high=close, low=close,
                               close=close, volume=1.0, price_change_pct=change, volatility=2.0))
    return rows


class _Store:
    def __init__(self, fail_audit: bool = False) -> None:
        self.personas = build_population(POP)
        self.runs: list = []
        self.audits: list = []
        self.fail_audit = fail_audit

    async def fetch_personas(self, population_id):
        return self.personas

    async def upsert_personas(self, personas):
        self.personas = list(personas)

    async def fetch_prices(self, symbol, start, end):
        return [p for p in _prices() if start <= p.date <= end]

    async def fetch_sentiments(self, symbol, start, end):
        return [DailySentiment(date=DAY, trader_sentiment=0.3, fed_sentiment=-0.1, overall_sentiment=0.1)]

    async def fetch_newspapers(self, symbol, start, end):
        return []

    async def fetch_latest_persona_states(self, population_id, symbol, before_date):
        latest = {}
        for record, days in sorted(self.runs, key=lambda x: (x[0].simulation_date, x[0].generated_at)):
            if record.simulation_date < before_date:
                latest.update({d.persona_code: d for d in days})
        return latest

    async def fetch_crowd_runs(self, population_id, symbol, start, end):
        return [r for r, _ in self.runs if start <= r.simulation_date <= end]

    async def append_crowd_run(self, record, days):
        self.runs.append((record, list(days)))

    async def upsert_crowd_run_audit(self, audit):
        if self.fail_audit:
            raise RuntimeError("audit table missing")
        self.audits.append(audit)


def _agent_factory(deviant: str | None = None):
    class _Agent:
        """Answers exactly what the rule table says; ``deviant`` buys regardless."""

        def __init__(self, persona, **kwargs) -> None:
            self.persona = persona

        async def run(self, payload):
            if self.persona.persona_code == deviant:
                decision = PersonaDecision(trigger="momentum_chase", action=OrderSide.BUY, size_pct=5)
            else:
                (trigger, action), _ = checklist_outcome(self.persona.archetype, payload, "018")
                decision = PersonaDecision(
                    trigger=trigger, action=action, size_pct=0 if action == OrderSide.HOLD else 10
                )
            digest = hashlib.sha256(build_persona_user_prompt(payload).encode("utf-8")).hexdigest()
            return PersonaCallResult(decision, digest, 0.0, 0, 0, 0.0)

        async def aclose(self) -> None:
            return None

    return _Agent


async def test_every_run_gets_an_audit_and_rule_followers_score_one(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store()
    record = await chain.run_crowd_day(SYM, DAY, store, population_id=POP, narrate=False)
    assert record is not None and len(store.runs) == 1
    [audit] = store.audits
    assert audit.run_id == record.run_id and audit.rule_version == "018"
    assert audit.n_evaluated == len(store.personas) == len(audit.items)
    assert audit.match_share == 1.0
    assert audit.n_rule_trades == audit.n_llm_trades
    assert audit.n_can_buy == len(store.personas)
    assert 0 < audit.cash_share < 1


async def test_one_person_off_the_rules_shows_up_by_name(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory(deviant="CAUT-01"))
    store = _Store()
    await chain.run_crowd_day(SYM, DAY, store, population_id=POP, narrate=False)
    [audit] = store.audits
    off = [i for i in audit.items if i.match is False]
    assert [i.persona_code for i in off] == ["CAUT-01"]
    assert audit.n_match == audit.n_evaluated - 1
    assert audit.match_share == pytest.approx((audit.n_evaluated - 1) / audit.n_evaluated, abs=1e-4)


async def test_a_failed_audit_write_never_sinks_the_stored_run(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store(fail_audit=True)
    record = await chain.run_crowd_day(SYM, DAY, store, population_id=POP, narrate=False)
    assert record is not None and len(store.runs) == 1
    assert not any("NOT STORED" in w for w in record.warnings)
    assert store.audits == []


async def test_rebuilt_inputs_are_byte_identical_to_what_the_agents_saw(monkeypatch) -> None:
    """The backfill audits stored runs on rebuilt inputs; on day two those include
    yesterday's retail chatter and whale alert, so the rebuild must match exactly."""
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store()
    first = await chain.run_crowd_day(SYM, DAY - timedelta(days=1), store, population_id=POP, narrate=False)
    second = await chain.run_crowd_day(SYM, DAY, store, population_id=POP, narrate=False)
    _, day_one = store.runs[0]
    _, day_two = store.runs[1]

    payloads = audit.rebuild_payloads(second, store.personas, day_two, {d.persona_code: d for d in day_one}, None)
    assert any(p["social"] for p in payloads.values()), "day two carries yesterday's social signals"
    for d in day_two:
        rebuilt = hashlib.sha256(build_persona_user_prompt(payloads[d.persona_code]).encode("utf-8")).hexdigest()
        assert rebuilt == d.input_hash, d.persona_code
    stored = store.audits[1]
    redone = chain.audit_day(second, store.personas, day_two, payloads)
    assert redone.model_dump(exclude={"computed_at"}) == stored.model_dump(exclude={"computed_at"})
    assert first.run_id != second.run_id


def test_rebuild_restores_the_key_order_jsonb_shuffles() -> None:
    """JSONB stores object keys in its own order; the prompt hash depends on ours."""
    market, _ = market_day.market_block(DAY, _prices())
    assert tuple(market) == market_day.MARKET_KEYS
    assert tuple(market_day.sentiment_block(None)) == market_day.SENTIMENT_KEYS
    shuffled = dict(reversed(list(market.items())))
    assert list(market_day.in_order(shuffled, market_day.MARKET_KEYS).items()) == list(market.items())
    assert list(market_day.in_order({"extra": 1, "rsi": 50.0}, market_day.MARKET_KEYS)) == ["rsi", "extra"]
