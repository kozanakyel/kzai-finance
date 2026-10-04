"""The chain runs reflexes and deposits before anyone is asked (plan 019 stage 2) — free tier.

Same in-memory store and rule-following fake agents as ``test_chain_audit.py``; nothing
is billed. The population is ``btc-v2`` from the home folders, so the two DCA savers,
the treasury and everyone with a stop are real people with real yaml numbers.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import ai.chains.crowd_simulation_chain as chain
from ai.config.crowd_config import DEFAULT_POPULATION_ID
from core.crowd import deposit_for, income_from_traits
from core.domain.crowd import OrderSide
from core.domain.entities import DailyPrice, DailySentiment
from tests.unit_tests.crowd.test_chain_audit import _agent_factory

SYM = "BTCUSDT"
MONDAY = date(2026, 10, 5)
FRIDAY = date(2026, 10, 9)


def _prices(last: date, last_change: float = -1.0) -> list[DailyPrice]:
    rows, close = [], 60_000.0
    for i in range(40, -1, -1):
        change = last_change if i == 0 else (1.5 if i % 2 else -0.8)
        close *= 1 + change / 100
        rows.append(DailyPrice(date=last - timedelta(days=i), open=close, high=close, low=close,
                               close=close, volume=1.0, price_change_pct=change, volatility=2.0))
    return rows


class _Store:
    def __init__(self, last: date, last_change: float = -1.0) -> None:
        self.personas: list = []
        self.runs: list = []
        self.audits: list = []
        self.last, self.last_change = last, last_change

    async def fetch_personas(self, population_id):
        return [p for p in self.personas if p.population_id == population_id]

    async def upsert_personas(self, personas):
        incoming = {p.persona_code: p for p in personas}
        self.personas = [p for p in self.personas if p.persona_code not in incoming] + list(incoming.values())

    async def fetch_prices(self, symbol, start, end):
        return [p for p in _prices(self.last, self.last_change) if start <= p.date <= end]

    async def fetch_sentiments(self, symbol, start, end):
        return [DailySentiment(date=end, trader_sentiment=0.1, fed_sentiment=0.0, overall_sentiment=0.0)]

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
        self.audits.append(audit)

    # Plan 019 stage 4: the tool snapshot reads a person's history and stored searches.
    async def fetch_population_days(self, population_id, symbol):
        return [d for _, days in self.runs for d in days]

    async def append_persona_tool_calls(self, calls):
        self.tool_calls = getattr(self, "tool_calls", []) + list(calls)

    async def fetch_persona_tool_calls(self, population_id, symbol, day):
        return [c for c in getattr(self, "tool_calls", []) if c.simulation_date == day]

    # Plan 019 stage 5: the words of the day, read back as tomorrow's feed.
    async def append_persona_messages(self, messages):
        self.messages = getattr(self, "messages", []) + list(messages)

    async def fetch_persona_messages(self, population_id, symbol, start, end):
        return [m for m in getattr(self, "messages", []) if start <= m.simulation_date <= end]

    # Plan 019 stage 6: Sunday beliefs, the newest reflection date per person is current.
    async def append_persona_beliefs(self, beliefs):
        self.beliefs = getattr(self, "beliefs", []) + list(beliefs)

    async def fetch_latest_persona_beliefs(self, population_id, symbol):
        latest: dict = {}
        for b in sorted(getattr(self, "beliefs", []), key=lambda b: (b.simulation_date, b.created_at)):
            cur = latest.get(b.persona_code)
            if cur and cur[0].simulation_date == b.simulation_date:
                cur.append(b)
            else:
                latest[b.persona_code] = [b]
        return latest

    async def fetch_persona_beliefs(self, population_id, symbol, start, end):
        return [b for b in getattr(self, "beliefs", []) if start <= b.simulation_date <= end]


async def test_a_population_with_homes_is_synced_from_them_on_first_use(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store(MONDAY)
    record = await chain.run_crowd_day(SYM, MONDAY, store, population_id="btc-v2", narrate=False)
    assert record is not None and record.n_personas == 38
    assert all(p.subtype and p.home_path for p in store.personas)
    assert DEFAULT_POPULATION_ID == "btc-v2"


async def test_monday_schedules_fire_without_a_call_and_are_disclosed(monkeypatch) -> None:
    called: list[str] = []
    base = _agent_factory()

    class _Counting(base):
        async def run(self, payload):
            called.append(self.persona.persona_code)
            return await super().run(payload)

    monkeypatch.setattr(chain, "PersonaAgent", _Counting)
    store = _Store(MONDAY)
    record = await chain.run_crowd_day(SYM, MONDAY, store, population_id="btc-v2", narrate=False)
    _, days = store.runs[0]
    scheduled = [d for d in days if d.decision.order_source == "schedule"]
    codes = {d.persona_code for d in scheduled}
    assert codes == {"METH-01", "METH-02", "WHALE-03"}, "the two DCA savers and the treasury buy on Monday"
    for d in scheduled:
        assert d.order.side == OrderSide.BUY and d.decision.trigger == "dca"
        assert d.input_hash == "" and d.tokens_in == 0 and d.cost_usd == 0.0
        assert "Scheduled buy" in d.decision.journal and d.persona_code not in called
    assert record.n_reflex_orders == len(scheduled) == 3
    assert record.n_called == 38 - 3 and len(called) == 35
    assert [f["code"] for f in record.payload["reflex_fills"]] == sorted(codes, key=lambda c: [d.persona_code for d in days].index(c))
    # The audit does not pretend to evaluate an order no model placed.
    [audit] = store.audits
    assert {i.persona_code for i in audit.items if i.match is None} == codes
    assert audit.n_evaluated == 35


async def test_friday_deposits_land_before_the_order_and_are_never_flow(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store(FRIDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, FRIDAY, store, population_id="btc-v2", narrate=False)
    _, days = store.runs[0]
    by_code = {p.persona_code: p for p in store.personas}
    expected = sum(deposit_for(income_from_traits(p.traits), FRIDAY) for p in store.personas)
    assert expected > 0 and record.deposits_usd == pytest.approx(expected, abs=0.01)
    for d in days:
        due = deposit_for(income_from_traits(by_code[d.persona_code].traits), FRIDAY)
        assert d.deposit_usd == due
        assert d.state_before.deposits_total_usd == due
        if due:
            assert d.state_before.cash_usd >= due
    # Deposits are not buys: nobody's flow includes them.
    assert record.buy_usd == pytest.approx(sum(d.order.usd for d in days if d.order.side == OrderSide.BUY), abs=0.01)
    assert sum(d.state_after.equity_usd for d in days) == pytest.approx(record.crowd_equity_usd, abs=0.5)


async def test_equity_sums_hold_across_a_deposit_day_and_a_reflex_day(monkeypatch) -> None:
    """Money conservation at the crowd level: equity after == equity before + deposits
    + what the orders moved in value terms (fees out), on the day's close."""
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store(FRIDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, FRIDAY, store, population_id="btc-v2", narrate=False)
    _, days = store.runs[0]
    before = sum(d.state_before.equity_usd for d in days)   # includes today's deposits
    fees = sum(d.order.fee_usd for d in days)
    after = sum(d.state_after.equity_usd for d in days)
    assert after == pytest.approx(before - fees, abs=1.0)
    assert record.deposits_usd == pytest.approx(sum(d.deposit_usd for d in days), abs=0.01)


async def test_v1_population_is_untouched_by_stage_two(monkeypatch) -> None:
    """btc-v1 has no reflexes, no schedules and no income: every order is still a decision."""
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory())
    store = _Store(MONDAY)
    record = await chain.run_crowd_day(SYM, MONDAY, store, population_id="btc-v1", narrate=False)
    _, days = store.runs[0]
    assert record.n_reflex_orders == 0 and record.deposits_usd == 0.0 and record.payload["reflex_fills"] == []
    assert all(d.decision.order_source == "decision" and d.deposit_usd == 0.0 for d in days)
    assert all("standing_orders" not in chain.build_persona_payload(
        p, d.state_before, {}, {}, None, None)["me"] for p, d in zip(sorted(store.personas, key=lambda x: x.persona_code), sorted(days, key=lambda x: x.persona_code)))
