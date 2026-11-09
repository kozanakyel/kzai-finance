"""Wake-ups between two closes: who looks, what they write, and how it reaches the close — free tier."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import pytest

import app.crowd.chain as chain
import app.crowd.wakes as wakes_mod
from app.people.models import FollowChange
from app.people.wake_service import WakeWords
from app.society.wakes import day_so_far, draw, local_slot, since_close, wake_messages
from tests.unit_tests.crowd.test_chain_network import _agent_factory, _MemoryStore

pytestmark = pytest.mark.free
DAY = date(2026, 10, 7)


class _WakeStore(_MemoryStore):
    async def append_society_memories(self, memories):
        self.society = getattr(self, "society", []) + list(memories)

    async def append_persona_wakes(self, wakes):
        self.wakes = getattr(self, "wakes", []) + list(wakes)

    async def fetch_persona_wakes(self, population_id, symbol, day):
        return sorted([w for w in getattr(self, "wakes", []) if w.simulation_date == day], key=lambda w: w.slot)

    async def fetch_society_memories(self, population_id, symbol, end_date):
        return []


class _CannedWake:
    def __init__(self, persona, *a, **k) -> None:
        self.persona = persona

    async def execute(self, prompt: str) -> WakeWords:
        code = self.persona.persona_code
        if code == "FOMO-03":
            return WakeWords(note="checked on the break, still red", post="holding, not adding today")
        if code == "FOMO-01":
            return WakeWords(note="saw 03's post", unfollow=FollowChange(code="FOMO-03", why="he keeps walking us into stops"))
        return WakeWords(note=f"{code} looked")

    def last_usage(self) -> dict:
        return {"input_tokens": 1000, "output_tokens": 50}


@pytest.fixture
def hermetic_wake(monkeypatch):
    async def jev(state: str):
        return {"looks": {"looks": 1.0}, "mood": {"anxious": 1.0}, "action": {"check_price": 1.0}}, 0.00003
    monkeypatch.setattr(wakes_mod, "jev_decide", jev)
    monkeypatch.setattr(wakes_mod, "wake_service_factory", _CannedWake)


def test_a_moment_is_placed_in_the_persons_own_day_and_drawn_the_same_way_twice():
    from app.crowd.population import load_home
    life = load_home("crowd-v3", "FOMO-08").life
    local, slot = local_slot(life, datetime(2026, 11, 5, 8, 0, tzinfo=timezone.utc))
    assert local == "11:00" and slot is not None and slot.checks_market, "Izmir is UTC+3: the coffee bar shift"
    probs = {"calm": 0.2, "anxious": 0.8}
    assert draw(probs, ("calm", "anxious"), "k") == draw(probs, ("calm", "anxious"), "k")
    hourly = [(datetime(2026, 11, 5, h, 0, tzinfo=timezone.utc), 100.0 + h) for h in range(1, 24)]
    seen = since_close(hourly, datetime(2026, 11, 5, 8, 0, tzinfo=timezone.utc), 100.0)
    assert seen["price"] == 108.0 and seen["move_since_close_pct"] == 8.0, "nothing after the wake moment"


async def test_a_wake_stores_who_looked_their_words_and_a_follow_change(hermetic_wake, monkeypatch):
    from tests.unit_tests.crowd.test_chain_audit import _agent_factory as quiet_agents
    monkeypatch.setattr(chain, "PersonaAgent", quiet_agents())       # nobody changes follows at the close
    store = _WakeStore(DAY)
    await chain.run_crowd_day("BTCUSDT", DAY - timedelta(days=1), store, population_id="crowd-v3", narrate=False)
    rows = await wakes_mod.run_wake("BTCUSDT", DAY, time(8, 0), store, "crowd-v3", [])
    assert rows and all(w.looked and w.mood == "anxious" and w.action == "check_price" for w in rows)
    assert {w.slot for w in rows} == {"wake-0800"} and all(w.local_time and w.cost_usd > 0 for w in rows)
    assert [r.kind for r in store.relations if r.persona_code == "FOMO-01"] == ["unfollow"], "a follow change at the wake"
    assert store.relations[-1].run_id is None
    post = [m for m in wake_messages(rows) if m.kind == "post"]
    assert [m.sender for m in post] == ["FOMO-03"]
    assert day_so_far(rows, "FOMO-03") == [{"time": rows[[w.persona_code for w in rows].index("FOMO-03")].local_time,
                                            "doing": rows[[w.persona_code for w in rows].index("FOMO-03")].doing,
                                            "mood": "anxious", "did": "check_price", "note": "checked on the break, still red"}]


async def test_the_close_reads_my_wake_notes_and_the_wake_posts(hermetic_wake, monkeypatch):
    seen: dict = {}
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory(seen))
    store = _WakeStore(DAY)
    await chain.run_crowd_day("BTCUSDT", DAY - timedelta(days=1), store, population_id="crowd-v3", narrate=False)
    await wakes_mod.run_wake("BTCUSDT", DAY, time(8, 0), store, "crowd-v3", [])
    await chain.run_crowd_day("BTCUSDT", DAY, store, population_id="crowd-v3", narrate=False)
    mine = seen["FOMO-03"][-1]["my_day_so_far"]
    assert mine and mine[0]["note"] == "checked on the break, still red"
    feed = seen["FOMO-02"][-1]["feed"] or []
    assert any(i["from"] == "FOMO-03" and i["text"] == "holding, not adding today" for i in feed), "FOMO-02 reads FOMO-03"
