"""Any registered coin runs the same day: fresh wallets, its own unit, its own decimals — free tier."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import app.crowd.chain as chain
from app.finance.models import OrderSide
from app.market.models import DailyPrice
from app.people.agent import PersonaCallResult
from app.people.models import PersonaDecision
from app.shared.errors import UnknownAssetError

DAY = date(2026, 11, 3)     # a Tuesday: no Sunday reflection, no Monday schedule
POP = "crowd-v2"


class _Store:
    """One population, wallets kept per symbol."""

    def __init__(self) -> None:
        self.personas = []
        self.runs: dict[str, list] = {}
        self.days: dict[str, list] = {}
        self.messages = []

    async def fetch_personas(self, population_id):
        return self.personas

    async def upsert_personas(self, personas):
        self.personas = list(personas)

    async def fetch_prices(self, symbol, start, end):
        base = 0.04 if symbol == "STRKUSDT" else 80_000.0
        rows = [
            DailyPrice(date=DAY - timedelta(days=i), open=base, high=base * 1.01, low=base * 0.99, close=base * (1 + i / 1000),
                       volume=1.0, price_change_pct=0.5, volatility=2.0)
            for i in range(30)
        ]
        return sorted(rows, key=lambda p: p.date)

    async def fetch_sentiments(self, symbol, start, end):
        return []

    async def fetch_newspapers(self, symbol, start, end):
        return []

    async def fetch_latest_persona_states(self, population_id, symbol, day):
        return {d.persona_code: d for d in self.days.get(symbol, [])}

    async def fetch_crowd_runs(self, population_id, symbol, start, end):
        return self.runs.get(symbol, [])

    async def fetch_persona_messages(self, *args):
        return []

    async def fetch_population_days(self, population_id, symbol):
        return self.days.get(symbol, [])

    async def fetch_latest_persona_beliefs(self, population_id, symbol):
        return {}

    async def fetch_persona_tool_calls(self, *args):
        return []

    async def append_crowd_run(self, record, days):
        self.runs.setdefault(record.symbol, []).append(record)
        self.days[record.symbol] = list(days)

    async def append_persona_tool_calls(self, calls):
        return None

    async def append_persona_messages(self, messages):
        self.messages.extend(messages)

    async def append_persona_beliefs(self, beliefs):
        return None

    async def upsert_crowd_run_audit(self, audit):
        return None


def _agent(seen: list[dict]):
    class Agent:
        def __init__(self, persona, **kwargs) -> None:
            pass

        async def run(self, payload) -> PersonaCallResult:
            seen.append(payload)
            decision = PersonaDecision(trigger="judgement", action=OrderSide.HOLD, read="unclear", journal="waiting")
            return PersonaCallResult(decision, "h", 0.0, 0, 0, 0.0)

        async def aclose(self) -> None:
            return None

    return Agent


@pytest.fixture
def store(monkeypatch) -> tuple[_Store, list[dict]]:
    seen: list[dict] = []
    monkeypatch.setattr(chain, "PersonaAgent", _agent(seen))
    return _Store(), seen


async def test_a_small_coin_runs_with_its_own_decimals_and_is_named_to_the_people(store) -> None:
    db, seen = store
    record = await chain.run_crowd_day("STRKUSDT", DAY, db, population_id=POP, narrate=False)
    assert record is not None and record.symbol == "STRKUSDT"
    assert record.payload["market"]["close"] == 0.04, "four decimals, not two"
    assert seen and all(p["asset"] == {"symbol": "STRKUSDT", "name": "Starknet", "unit": "STRK"} for p in seen)
    assert all(d.state_before.units > 0 or d.state_before.cash_usd > 0 for d in db.days["STRKUSDT"])


async def test_each_coin_keeps_its_own_ledger_for_the_same_people(store) -> None:
    db, _ = store
    await chain.run_crowd_day("BTCUSDT", DAY, db, population_id=POP, narrate=False)
    await chain.run_crowd_day("STRKUSDT", DAY, db, population_id=POP, narrate=False)
    btc = {d.persona_code: d for d in db.days["BTCUSDT"]}
    strk = {d.persona_code: d for d in db.days["STRKUSDT"]}
    assert btc.keys() == strk.keys() and len(btc) == 38, "the same roster runs both coins"
    code = next(iter(btc))
    assert strk[code].state_before.units > btc[code].state_before.units or not btc[code].state_before.units
    assert strk[code].state_before.cash_usd == btc[code].state_before.cash_usd, "both start from the same dollars"


async def test_an_unknown_symbol_fails_at_once_with_the_way_to_register_it(store) -> None:
    db, seen = store
    with pytest.raises(UnknownAssetError, match="assets-register"):
        await chain.run_crowd_day("NOPEUSDT", DAY, db, population_id=POP, narrate=False)
    assert not seen, "nobody is asked about a coin the registry does not know"
