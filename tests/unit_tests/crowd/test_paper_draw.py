"""Did they open the paper today? Jev's draw at the close — free tier, Jev replaced, no network.

People with a written life (crowd-v3) are asked; whoever did not open the paper gets no pages,
front page included, and can still open any section with ``read_section``. A Jev failure
leaves the paper open. A population without written lives is never asked.
"""
from __future__ import annotations

from datetime import date, datetime

import pytest

import app.crowd.chain as chain
import app.crowd.paper as paper
from app.finance.models import OrderSide
from app.market.models import DailyNewspaper
from app.people.agent import PersonaCallResult
from app.people.models import PersonaDecision
from tests.unit_tests.crowd.test_chain_network import _MemoryStore

pytestmark = pytest.mark.free
DAY = date(2026, 10, 6)
DIGEST = {
    "front_page": "Bitcoin slips as Nasdaq falls. Fed speakers stay cautious.",
    "macro_economic": "The Fed held rates. Markets expect one cut by December.",
    "regulatory_political": "The SEC delayed two ETF decisions. Congress is out this week.",
    "geopolitical_global": "Oil rose on shipping worries. Gold held near its high.",
    "markets": "Nasdaq fell 1.2%. Nvidia led the losses. Gold rose.",
    "coin_news": "Bitcoin fell below its 50-day average. ETF outflows continued.",
    "market_analysis": "Funding turned negative. Open interest fell.",
    "technical_trading": "RSI near 45. Support at the September low.",
    "social_pulse": "Retail chatter turned gloomy. Fewer posts about buying the dip.",
}
# Jev reads a life, not a code: each test person is found by their job in life.yaml.
NOT_OPENED = ("FOMO-08", "barista at a specialty coffee bar")
FAILS = ("FOMO-02", "online shop selling phone cases")
OPENED = "FOMO-01"


class _PaperStore(_MemoryStore):
    async def fetch_newspapers(self, symbol, start, end):
        return [DailyNewspaper(date=DAY, generated_at=datetime(2026, 10, 7, 0, 30), digest=dict(DIGEST))]


def _agent_factory(seen: dict, offered: dict):
    class _Agent:
        def __init__(self, persona, **kwargs) -> None:
            self.persona = persona
            offered[persona.persona_code] = [s["function"]["name"] for s in kwargs.get("tool_schemas") or []]

        async def run(self, payload):
            seen[self.persona.persona_code] = payload
            decision = PersonaDecision(trigger="judgement", action=OrderSide.HOLD, size_pct=0, journal="j")
            return PersonaCallResult(decision, "h", 0.0, 0, 0, 0.0)

        async def aclose(self) -> None:
            return None

    return _Agent


@pytest.fixture
def jev(monkeypatch) -> list[str]:
    states: list[str] = []

    async def fake(state: str):
        states.append(state)
        if FAILS[1] in state:
            raise RuntimeError("OpenRouter is down")
        if NOT_OPENED[1] in state:
            return {"opened": {"yes": 0.0, "no": 1.0}}, 0.00002
        return {"opened": {"yes": 1.0, "no": 0.0}}, 0.00002

    monkeypatch.setattr(paper, "jev_paper", fake)
    return states


async def _run_day(monkeypatch) -> tuple[dict, dict, dict]:
    seen: dict = {}
    offered: dict = {}
    monkeypatch.setattr(chain, "PersonaAgent", _agent_factory(seen, offered))
    store = _PaperStore(DAY)
    await chain.run_crowd_day("BTCUSDT", DAY, store, population_id="crowd-v3", narrate=False)
    [(_, days)] = store.runs
    return seen, offered, {d.persona_code: d for d in days}


async def test_who_opened_the_paper_reads_their_pages_and_who_did_not_has_none(jev, monkeypatch):
    seen, offered, days = await _run_day(monkeypatch)
    assert len(jev) == len(seen) == 38, "everyone who looked today was asked, all of them have a written life"

    assert seen[OPENED]["my_pages"], "opened: their pages are there"
    assert days[OPENED].decision.paper_opened is True and days[OPENED].decision.paper_opened_p == 1.0
    assert days[OPENED].cost_usd == pytest.approx(0.00002), "the Jev call is on the person's day"

    code = NOT_OPENED[0]
    assert seen[code]["my_pages"] is None, "did not open it: no pages, front page included"
    assert "read_section" in offered[code], "they can still open a section themselves"
    assert days[code].decision.paper_opened is False and days[code].decision.paper_opened_p == 0.0

    code = FAILS[0]
    assert seen[code]["my_pages"], "Jev failed: the paper stays open"
    assert days[code].decision.paper_opened is True and days[code].decision.paper_opened_p is None

    assert all("read_section" in names for names in offered.values()), "the paper is open to everyone, no budget"
    state = next(s for s in jev if NOT_OPENED[1] in s)
    assert "Izmir" in state and "Their usual day:" in state and "Their wallet:" in state and "Today is Tuesday" in state


async def test_a_population_without_written_lives_is_never_asked(jev, monkeypatch):
    from tests.unit_tests.crowd.test_chain_audit import POP
    from tests.unit_tests.crowd.test_chain_audit import _agent_factory as rule_agents
    from tests.unit_tests.crowd.test_chain_reflexes import _Store

    class _Store2(_Store):
        async def fetch_newspapers(self, symbol, start, end):
            return [DailyNewspaper(date=DAY, generated_at=datetime(2026, 10, 7, 0, 30), digest=dict(DIGEST))]

    monkeypatch.setattr(chain, "PersonaAgent", rule_agents())
    store = _Store2(DAY)
    await chain.run_crowd_day("BTCUSDT", DAY, store, population_id=POP, narrate=False)
    assert jev == [], "no life, no question: they read as before"
    assert all(d.decision.paper_opened is None for d in store.runs[0][1])


async def test_the_draw_is_the_same_for_the_same_person_and_day(monkeypatch):
    async def coin(state: str):
        return {"opened": {"yes": 0.5, "no": 0.5}}, 0.0

    monkeypatch.setattr(paper, "jev_paper", coin)
    states = {f"P-{i:02d}": f"state {i}" for i in range(20)}
    first = await paper.draw_papers("crowd-v3", DAY, states)
    again = await paper.draw_papers("crowd-v3", DAY, states)
    assert {c: d.opened for c, d in first.items()} == {c: d.opened for c, d in again.items()}
    assert {d.opened for d in first.values()} == {True, False}, "a real draw, not always one side"
    assert all(d.p_opened == 0.5 for d in first.values())
    other_day = await paper.draw_papers("crowd-v3", date(2026, 10, 7), states)
    assert {c: d.opened for c, d in other_day.items()} != {c: d.opened for c, d in first.items()}, "keyed by day"


async def test_a_jev_failure_or_an_empty_answer_leaves_the_paper_open(monkeypatch):
    async def broken(state: str):
        if state == "empty":
            return {}, 0.0
        raise TimeoutError("no answer")

    monkeypatch.setattr(paper, "jev_paper", broken)
    out = await paper.draw_papers("crowd-v3", DAY, {"A": "boom", "B": "empty"})
    assert out["A"].opened is True and out["A"].p_opened is None and out["A"].cost_usd == 0.0
    assert out["B"].opened is True and out["B"].p_opened is None
