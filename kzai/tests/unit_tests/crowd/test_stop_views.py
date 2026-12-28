"""On a night a stop sells for someone they are asked too, and the answer reaches nothing — free tier.

Two days of ``crowd-v2`` from the home folders: a quiet Tuesday, then a Wednesday that falls
far enough to fire stops. Every fake agent answers BUY everything, posts, follows and sets a
new stop, so anything of a view that leaked into the crowd would show.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

import pytest

from app.crowd import chain
from app.finance.models import OrderSide
from app.people.agent import PersonaCallResult
from app.people.models import FollowChange, PersonaDecision
from tests.unit_tests.crowd.test_chain_reflexes import _Store

pytestmark = pytest.mark.free
SYM, POP = "BTCUSDT", "crowd-v2"
D1, D2, D3 = date(2026, 10, 6), date(2026, 10, 7), date(2026, 10, 8)
SAID = "What a stopped person said tonight"


class _ViewStore(_Store):
    def __init__(self, broken: bool = False) -> None:
        super().__init__(D1, last_change=0.1)
        self.views: list = []
        self.relations: list = []
        self.broken = broken

    async def append_persona_stop_views(self, views):
        assert self.runs and self.runs[-1][0].run_id == views[0].run_id, "the run is stored first"
        if self.broken:
            raise RuntimeError("table missing")
        self.views += views

    async def append_persona_relations(self, relations):
        self.relations += relations

    async def fetch_persona_relations(self, population_id, symbol, end):
        return [r for r in self.relations if r.simulation_date <= end]


class _Agents:
    """Every call made, in order, with what it was sent."""

    def __init__(self, store: _ViewStore) -> None:
        self.store, self.calls = store, []

    def __call__(self, persona, *, system_prompt=None, tool_runner=None, **_):
        outer = self

        class _Agent:
            async def run(self, payload):
                late = bool(outer.store.runs) and outer.store.runs[-1][0].simulation_date == outer.store.last
                sent = json.dumps(payload, sort_keys=True, default=str)
                outer.calls.append((outer.store.last, persona.persona_code, late, payload, system_prompt))
                if late:
                    await tool_runner.call("price_history", {"days": 7})
                decision = PersonaDecision(trigger="judgement", action=OrderSide.HOLD, prompt_version="020", journal="Quiet.")
                if late:
                    decision = PersonaDecision(
                        trigger="judgement", action=OrderSide.BUY, size_pct=100, prompt_version="020", journal=SAID, post=SAID,
                        outlook_tomorrow="up", plan=SAID, follow=FollowChange(code="WHALE-01", why=SAID),
                        standing_orders=[{"kind": "stop", "pct": -1.0, "sell_pct": 100}])
                return PersonaCallResult(decision, hashlib.sha256(sent.encode()).hexdigest(), 1.0, 1000, 100, 0.004)

            async def aclose(self):
                return None

        return _Agent()


async def _three_nights(monkeypatch, *, mode: str = "live", broken: bool = False) -> tuple[_ViewStore, _Agents]:
    store = _ViewStore(broken)
    agents = _Agents(store)
    monkeypatch.setattr(chain, "PersonaAgent", agents)
    monkeypatch.setattr(chain, "run_mode", lambda day: mode)
    monkeypatch.setattr(chain, "_live_searcher", lambda: None)
    for day, change in ((D1, 0.1), (D2, -30.0), (D3, 0.5)):
        store.last, store.last_change = day, change
        assert await chain.run_crowd_day(SYM, day, store, population_id=POP) is not None
    return store, agents


def _stopped(store: _ViewStore, day: date) -> dict:
    (days,) = [d for r, d in store.runs if r.simulation_date == day]
    return {d.persona_code: d for d in days if d.decision.trigger == "stop_loss"}


async def test_everyone_a_stop_sold_for_is_asked_once_and_the_stop_still_sells(monkeypatch) -> None:
    store, agents = await _three_nights(monkeypatch)
    sold = _stopped(store, D2)
    assert sold and all(d.order.side == OrderSide.SELL and d.decision.order_source == "reflex" for d in sold.values())
    views = {v.persona_code: v for v in store.views if v.simulation_date == D2}
    assert set(views) == set(sold) and len([v for v in store.views if v.simulation_date == D2]) == len(sold)
    assert sorted(c for d, c, late, *_ in agents.calls if d == D2 and late) == sorted(sold)
    for code, view in views.items():
        assert view.rule == "stop_loss" and view.decision.action == OrderSide.BUY and view.decision.outlook_tomorrow == "up"
        assert [c["tool"] for c in view.tool_calls] == ["price_history"]
        assert view.cost_usd >= 0.004 and view.input_hash and view.would_have_looked


async def test_the_question_shows_the_wallet_before_the_sale_and_never_says_the_stop_fired(monkeypatch) -> None:
    store, agents = await _three_nights(monkeypatch)
    sold = _stopped(store, D2)
    late = {code: (payload, prompt) for d, code, after, payload, prompt in agents.calls if d == D2 and after}
    usual = {code: (payload, prompt) for d, code, after, payload, prompt in agents.calls if d == D1 and not after}
    for code, (payload, prompt) in late.items():
        before = sold[code].state_before
        assert payload["wallet"]["units"] == round(before.units, 6) > 0
        assert payload["wallet"]["cash_usd"] == round(before.cash_usd, 2)
        assert payload["my_standing_orders"] == usual[code][0]["my_standing_orders"], "the stop reads as it does every night"
        assert payload.keys() == usual[code][0].keys() and prompt == usual[code][1], "the prompt of any other night"


def _stored(store: _ViewStore) -> str:
    """Everything the crowd keeps and reads back, without ids and clocks."""
    volatile = {"id", "run_id", "generated_at", "created_at", "called_at", "computed_at"}
    rows = [
        *(r.model_dump(mode="json", exclude=volatile) for r, _ in store.runs),
        *(d.model_dump(mode="json", exclude=volatile) for _, days in store.runs for d in days),
        *(m.model_dump(mode="json", exclude=volatile) for m in getattr(store, "messages", [])),
        *(c.model_dump(mode="json", exclude=volatile) for c in getattr(store, "tool_calls", [])),
        *(r.model_dump(mode="json", exclude=volatile) for r in store.relations),
        *(a.model_dump(mode="json", exclude=volatile) for a in store.audits),
    ]
    return json.dumps(rows, sort_keys=True)


async def test_the_answer_enters_nothing_tonight_or_tomorrow(monkeypatch) -> None:
    """The same three nights with and without the question store the same runs, wallets, journals,
    words, follows, tool calls and audits, and the next night sends the same inputs."""
    asked, asked_agents = await _three_nights(monkeypatch)

    async def nobody(*args, **kwargs):
        return []

    monkeypatch.setattr(chain, "ask_stop_views", nobody)
    monkeypatch.setattr(_ViewStore, "append_persona_stop_views", nobody)
    silent, silent_agents = await _three_nights(monkeypatch)
    assert asked.views and not silent.views
    assert _stored(asked) == _stored(silent)
    assert SAID not in _stored(asked)

    def sent(agents):
        return [(d, code, payload, prompt) for d, code, late, payload, prompt in agents.calls if not late]

    assert sent(asked_agents) == sent(silent_agents)


async def test_a_replay_asks_nobody_and_a_failed_view_costs_a_log_line(monkeypatch) -> None:
    replayed, agents = await _three_nights(monkeypatch, mode="replay")
    assert _stopped(replayed, D2) and not replayed.views and not any(late for _, _, late, *_ in agents.calls)
    broken, _ = await _three_nights(monkeypatch, broken=True)
    assert [r.simulation_date for r, _ in broken.runs] == [D1, D2, D3]
    assert not any("stop" in w.lower() or "table missing" in w for r, _ in broken.runs for w in r.warnings)


async def test_nobody_is_asked_when_the_run_could_not_be_stored(monkeypatch) -> None:
    store = _ViewStore()
    agents = _Agents(store)
    monkeypatch.setattr(chain, "PersonaAgent", agents)
    monkeypatch.setattr(chain, "run_mode", lambda day: "live")
    monkeypatch.setattr(chain, "_live_searcher", lambda: None)
    await chain.run_crowd_day(SYM, D1, store, population_id=POP)

    async def down(*args):
        raise RuntimeError("database down")

    monkeypatch.setattr(store, "append_crowd_run", down)
    store.last, store.last_change = D2, -30.0
    await chain.run_crowd_day(SYM, D2, store, population_id=POP)
    assert not store.views and not any(d == D2 and late for d, _, late, *_ in agents.calls)


async def test_someone_who_would_have_slept_is_asked_and_marked(monkeypatch) -> None:
    monkeypatch.setattr(chain, "looks_today", lambda *args, **kwargs: False)
    store, _ = await _three_nights(monkeypatch)
    assert store.views and not any(v.would_have_looked for v in store.views)
