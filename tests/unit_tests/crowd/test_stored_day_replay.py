"""A real stored day replays to the same numbers.

The fixture is 2026-11-06 as production stored it: the people, their wallets the day
before, the prices, the scores, and what each person answered. It is renamed the way the
migration renames the columns, and the JSON inside the rows keeps its old keys, exactly
what the database mapper reads after the migration.

Replaying it through today's code with those same answers must reproduce every order, every
wallet, the flows, the book and the verdict the older code stored (the payoff matrix no longer
counts exits that already fired, see the run-numbers test). The
words a model wrote never reach a number, so this pins the whole money path.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

import app.crowd.chain as chain
from app.crowd.attention import looks_today
from app.infra.db.mappers import crowd_mapper
from app.market.models import DailyNewspaper, DailyPrice, DailySentiment
from app.finance.models import OrderSide
from app.people.agent import PersonaCallResult
from app.people.models import PersonaDecision

STORED = json.loads((Path(__file__).parent / "fixtures" / "stored_day_2026-11-06.json").read_text(encoding="utf-8"))
POP, SYM = STORED["population_id"], STORED["symbol"]
DAY, PREVIOUS = date.fromisoformat(STORED["day"]), date.fromisoformat(STORED["previous_day"])


def row(data: dict) -> SimpleNamespace:
    return SimpleNamespace(**data)


# The repository orders by archetype, then code; float sums depend on that order.
PERSONAS = sorted((crowd_mapper.persona_orm_to_domain(row(p)) for p in STORED["personas"]),
                  key=lambda p: (p.archetype, p.persona_code))
STORED_DAYS = {d["persona_code"]: crowd_mapper.persona_day_orm_to_domain(row(d)) for d in STORED["days"]}
PREVIOUS_DAYS = {d["persona_code"]: crowd_mapper.persona_day_orm_to_domain(row(d)) for d in STORED["previous_days"]}
STORED_RUN = crowd_mapper.crowd_run_orm_to_domain(row(STORED["run"]))
PREVIOUS_RUN = crowd_mapper.crowd_run_orm_to_domain(row(STORED["previous_run"]))

# 2026-11-21: a band no longer buys back while the person's own stop is still disarmed. On
# 6 Nov CAUT-01 (-8.0%) and CAUT-02 (-12.4%) had both been stopped out, and their bands bought
# back $5,359 and $6,883; today's code leaves them to their attention draw (CAUT-01 does not
# look, CAUT-02 is asked and holds). Everyone else's day,
# and every number those two orders do not enter, must still be identical.
CHANGED_ON_PURPOSE: tuple[str, ...] = ("CAUT-01", "CAUT-02")


class _Store:
    def __init__(self) -> None:
        self.record = None
        self.days: list = []
        self.audit = None
        self.asked: list[str] = []

    async def fetch_personas(self, population_id):
        return PERSONAS

    async def fetch_prices(self, symbol, start, end):
        rows = [DailyPrice(**{k: p[k] for k in DailyPrice.model_fields}) for p in STORED["prices"]]
        return [p for p in rows if start <= p.date <= end]

    async def fetch_sentiments(self, symbol, start, end):
        s = STORED["sentiment"]
        return [DailySentiment(**{k: s[k] for k in DailySentiment.model_fields if k in s})]

    async def fetch_newspapers(self, symbol, start, end):
        return [DailyNewspaper(symbol=symbol, date=DAY, generated_at=STORED_RUN.generated_at, digest=STORED["digest"], payload={}, sources_ok=6,
                               sources_total=6, warnings=[])]

    async def fetch_latest_persona_states(self, population_id, symbol, day):
        return PREVIOUS_DAYS

    async def fetch_crowd_runs(self, population_id, symbol, start, end):
        return [PREVIOUS_RUN]

    async def fetch_persona_messages(self, *args):
        return []

    async def fetch_population_days(self, population_id, symbol):
        return list(PREVIOUS_DAYS.values())

    async def fetch_latest_persona_beliefs(self, population_id, symbol):
        return {}

    async def fetch_persona_tool_calls(self, *args):
        return []

    async def append_crowd_run(self, record, days):
        self.record, self.days = record, list(days)

    async def append_persona_tool_calls(self, calls):
        return None

    async def append_persona_messages(self, messages):
        return None

    async def append_persona_beliefs(self, beliefs):
        return None

    async def upsert_crowd_run_audit(self, audit):
        self.audit = audit


def _answering_with_the_stored_decision(store: _Store):
    class Agent:
        def __init__(self, persona, **kwargs) -> None:
            self.code = persona.persona_code

        async def run(self, payload) -> PersonaCallResult:
            store.asked.append(self.code)
            stored = STORED_DAYS[self.code]
            if self.code in CHANGED_ON_PURPOSE:
                # Their reflex no longer fires, so they are asked; they would have held.
                return PersonaCallResult(PersonaDecision(action=OrderSide.HOLD, journal="held"), "", 0.0, 0, 0, 0.0)
            assert stored.decision.order_source == "decision", f"{self.code} was not asked on the stored day"
            return PersonaCallResult(stored.decision, stored.input_hash, 0.0, 0, 0, 0.0)

        async def aclose(self) -> None:
            return None

    return Agent


@pytest.fixture
async def replayed(monkeypatch) -> _Store:
    store = _Store()
    monkeypatch.setattr(chain, "looks_today", looks_today)       # the real seeded draw
    monkeypatch.setattr(chain, "PersonaAgent", _answering_with_the_stored_decision(store))
    await chain.run_crowd_day(SYM, DAY, store, population_id=POP, narrate=False)
    assert store.record is not None
    return store


async def test_the_same_people_are_asked_and_the_same_people_sleep(replayed: _Store) -> None:
    sources = {d.persona_code: d.decision.order_source for d in replayed.days}
    assert {c: sources[c] for c in CHANGED_ON_PURPOSE} == {"CAUT-01": "asleep", "CAUT-02": "decision"}
    expected = sorted([c for c, d in STORED_DAYS.items() if d.decision.order_source == "decision"] + ["CAUT-02"])
    assert sorted(replayed.asked) == expected
    assert {c: s for c, s in sources.items() if c not in CHANGED_ON_PURPOSE} == {
        c: d.decision.order_source for c, d in STORED_DAYS.items() if c not in CHANGED_ON_PURPOSE}


async def test_every_order_and_wallet_is_identical(replayed: _Store) -> None:
    assert len(replayed.days) == len(STORED_DAYS) == 38
    for d in replayed.days:
        stored = STORED_DAYS[d.persona_code]
        if d.persona_code in CHANGED_ON_PURPOSE:
            assert d.order.side == OrderSide.HOLD and stored.order.side == OrderSide.BUY, d.persona_code
            assert d.state_before.model_dump(mode="json") == stored.state_before.model_dump(mode="json"), d.persona_code
            continue
        assert d.order.model_dump() == stored.order.model_dump(), d.persona_code
        assert d.state_before.model_dump(mode="json") == stored.state_before.model_dump(mode="json"), d.persona_code
        assert d.state_after.model_dump(mode="json") == stored.state_after.model_dump(mode="json"), d.persona_code
        assert d.deposit_usd == stored.deposit_usd, d.persona_code


async def test_the_run_numbers_and_the_verdict_are_identical(replayed: _Store) -> None:
    fields = (
        "close", "n_personas", "deposits_usd", "sell_usd", "heads_sell",
        "verdict", "verdict_margin", "belief_balance", "pent_up_buy_usd", "pent_up_sell_usd",
    )
    record = replayed.record
    for name in fields:
        assert getattr(record, name) == getattr(STORED_RUN, name), name
    gone = sum(STORED_DAYS[c].order.usd for c in CHANGED_ON_PURPOSE)
    assert record.buy_usd == pytest.approx(STORED_RUN.buy_usd - gone, abs=0.02)
    assert record.heads_buy == STORED_RUN.heads_buy - len(CHANGED_ON_PURPOSE)
    assert record.heads_hold == STORED_RUN.heads_hold + len(CHANGED_ON_PURPOSE)
    assert record.n_reflex_orders == STORED_RUN.n_reflex_orders - len(CHANGED_ON_PURPOSE)
    assert record.heads_asleep == STORED_RUN.heads_asleep + 1, "CAUT-01 did not look"
    # The payoff matrix is the one number that moved on purpose (2026-11-21): the stored row
    # counted stops that had already fired, today's matrix leaves a disarmed exit out as the
    # reflex engine does. Same shocks, never more forced selling than the stored row.
    assert [f.shock_pct for f in record.forced_flows] == [f.shock_pct for f in STORED_RUN.forced_flows]
    for now, then in zip(record.forced_flows, STORED_RUN.forced_flows):
        assert now.forced_sell_usd <= then.forced_sell_usd and now.n_forced_sellers <= then.n_forced_sellers
    down5 = record.forced_flows[0]
    assert (down5.n_forced_sellers, down5.forced_sell_usd) == (13, 675963.03)
    assert record.payload["market"] == STORED_RUN.payload["market"]
    assert record.payload["sentiment"] == STORED_RUN.payload["sentiment"], "old rows read back with the asset key"
    untouched = lambda rows: [r for r in rows if r["archetype"] != "cautious_investor"]  # noqa: E731
    assert untouched(record.payload["cohort_flows"]) == untouched(STORED_RUN.payload["cohort_flows"])
    assert record.payload["belief"] == STORED_RUN.payload["belief"]


async def test_the_rule_audit_counts_are_identical(replayed: _Store) -> None:
    stored = STORED["audit"][0]
    audit = replayed.audit
    for name in ("n_people", "n_can_buy", "n_can_sell", "n_judgement"):
        assert getattr(audit, name) == stored[name], name
    assert audit.n_evaluated == stored["n_evaluated"] + 1, "CAUT-02 is a decision now, not a reflex"
    assert audit.cash_share == pytest.approx(stored["cash_share"], abs=0.002), "two band buys fewer"


def test_old_json_keys_read_back_under_the_new_names() -> None:
    d = next(iter(STORED["days"]))
    assert "btc_units" in d["state_after"], "the fixture keeps the keys production stored"
    assert crowd_mapper.persona_day_orm_to_domain(row(d)).state_after.units == d["state_after"]["btc_units"]
    assert isinstance(STORED_RUN.run_id, UUID)
