"""Two rounds, asleep rows and the evening round in the chain — free tier."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import app.crowd.chain as chain
from app.people.agent import PersonaCallResult
from app.crowd.attention import looks_today as real_looks_today
from app.finance.models import OrderSide
from app.people.models import PersonaDecision
from app.people.models import DirectMessage
from tests.unit_tests.crowd.test_chain_audit import _agent_factory
from tests.unit_tests.crowd.test_chain_reflexes import _Store

pytestmark = pytest.mark.free
SYM = "BTCUSDT"
TUESDAY = date(2026, 10, 6)


class _TalkingAgent:
    """Round A people post; FOMO-03 DMs his sister; everyone reads bullish and holds."""

    seen: dict[str, dict] = {}

    def __init__(self, persona, **kwargs) -> None:
        self.persona = persona
        self.judgement = kwargs.get("judgement", False)

    async def run(self, payload):
        _TalkingAgent.seen[self.persona.persona_code] = payload
        if not self.judgement:
            return await _agent_factory()(self.persona).run(payload)
        code = self.persona.persona_code
        decision = PersonaDecision(
            trigger="judgement", action=OrderSide.HOLD, read="bullish", conviction="light", grounding_ok=True,
            prompt_version="019", journal="held",
            post=f"{code} says: green again." if self.persona.traits.get("round") == "A" else None,
            dms=[DirectMessage(to="CAUT-04", text="Read the suit before you add.")] if code == "FOMO-03" else [],
        )
        return PersonaCallResult(decision, "h" * 64, 0.0, 10, 1, 0.0001)

    async def aclose(self):
        return None


_TalkStore = _Store


@pytest.fixture
def talking(monkeypatch):
    """The real attention draw (the crowd conftest wakes everyone) and the talking agent."""
    monkeypatch.setattr(chain, "PersonaAgent", _TalkingAgent)
    monkeypatch.setattr(chain, "looks_today", real_looks_today)
    _TalkingAgent.seen.clear()


async def test_round_a_posts_reach_round_b_the_same_day_and_everything_else_tomorrow(talking) -> None:
    store = _TalkStore(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2", narrate=False)
    _, days = store.runs[0]
    by_code = {d.persona_code: d for d in days}
    early = {d.persona_code for d in days if d.round == "A"}
    assert early <= {"FOMO-03", "WHALE-01", "WHALE-02", "WHALE-03", "SPEC-03", "SPEC-04"} and early
    # Round A people saw no post of today; a Round B follower of FOMO-03 saw his post and his sister her DM.
    for code in early:
        assert not any(f["when"].startswith("today") for f in (_TalkingAgent.seen[code]["feed"] or []))
    if "FOMO-01" in _TalkingAgent.seen and by_code["FOMO-01"].round == "B":
        feed = _TalkingAgent.seen["FOMO-01"]["feed"]
        assert feed and any(f["from"] == "FOMO-03" and f["kind"] == "post" and f["when"] == "today, round A" for f in feed)
    if by_code["CAUT-04"].round == "B" and "FOMO-03" in early:
        feed = _TalkingAgent.seen["CAUT-04"]["feed"]
        assert any(f["kind"] == "dm" and f["from"] == "FOMO-03" for f in feed)
        assert not any(f["kind"] == "dm" for f in (_TalkingAgent.seen.get("CAUT-05", {}).get("feed") or [])), "a DM reaches only its recipient"
    stored = store.messages
    assert record.heads_asleep > 0, "with the real draw some people do not look"
    assert stored and all(m.run_id == record.run_id and m.population_id == "crowd-v2" for m in stored)
    kinds = {m.kind for m in stored}
    assert kinds >= {"post", "group"} and ("dm" in kinds) == ("FOMO-03" in early)
    assert record.payload["n_messages"] == len(stored) and record.payload["top_posts"]
    evening = [m for m in stored if m.round == "evening"]
    assert evening and all(m.kind == "group" and m.recipient for m in evening)
    assert record.cost_usd > sum(d.cost_usd for d in days), "the evening round is paid for and disclosed"
    # Next day: yesterday's Round B posts, DMs and group messages are in the feed.
    store.last = TUESDAY + timedelta(days=1)
    await chain.run_crowd_day(SYM, TUESDAY + timedelta(days=1), store, population_id="crowd-v2", narrate=False)
    group_readers = [c for c, p in _TalkingAgent.seen.items() if p.get("feed") and any(f["kind"] == "group" for f in p["feed"])]
    assert group_readers, "group messages are read the next day"


async def test_asleep_people_get_a_row_no_call_and_keep_the_sums(talking, monkeypatch) -> None:
    monkeypatch.setattr(chain, "looks_today", lambda pop, code, day, att, state, move, traits: not code.startswith("CAUT-0"))
    store = _TalkStore(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2", narrate=False)
    _, days = store.runs[0]
    asleep = [d for d in days if d.decision.asleep]
    assert {d.persona_code for d in asleep} == {f"CAUT-0{i}" for i in range(1, 10)} - {d.persona_code for d in days if d.decision.order_source in ("reflex", "schedule")}
    for d in asleep:
        assert d.order.side == OrderSide.HOLD and d.input_hash == "" and d.tokens_in == 0 and d.round is None
        assert d.decision.order_source == "asleep" and d.persona_code not in _TalkingAgent.seen
    assert record.heads_asleep == len(asleep) and record.heads_hold >= record.heads_asleep
    assert record.n_called == 38 - record.n_reflex_orders - record.heads_asleep
    assert sum(d.state_after.equity_usd for d in days) == pytest.approx(record.crowd_equity_usd, abs=0.5)
    [audit] = store.audits
    assert all(i.match is None for i in audit.items if i.persona_code in {d.persona_code for d in asleep})
    assert record.payload["belief"]["heads_no_read"] >= len(asleep)


async def test_bored_people_are_told_and_v1_has_no_rounds(talking) -> None:
    store = _TalkStore(TUESDAY, last_change=0.1)
    await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2", narrate=False)
    assert all("bored" in p["me"] for c, p in _TalkingAgent.seen.items() if "feed" in p)
    v1 = _TalkStore(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, TUESDAY, v1, population_id="crowd-v1", narrate=False)
    _, days = v1.runs[0]
    assert record.heads_asleep == 0 and all(d.round is None for d in days) and not getattr(v1, "messages", [])
