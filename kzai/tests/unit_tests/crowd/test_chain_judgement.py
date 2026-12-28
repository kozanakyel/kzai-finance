"""The chain runs folder-minted people through the judgement stack — free tier.

A fake judgement agent returns evidence, a read and a conviction; nothing is billed. Pins
that crowd-v2 people get the ten-block input and the stack, that crowd-v1 people keep the
checklist, that belief sits beside the verdict and never in it, and that a standing
order a person asks for runs the next day.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta

import app.crowd.chain as chain
from app.finance.models import OrderSide, StandingOrder
from app.people.agent import PersonaCallResult
from app.people.decide_prompt import DECIDE_INPUT_BLOCKS, build_decide_user_prompt
from app.people.models import Evidence, PersonaDecision
from tests.unit_tests.crowd.test_chain_audit import _agent_factory
from tests.unit_tests.crowd.test_chain_reflexes import _Store

SYM = "BTCUSDT"
TUESDAY = date(2026, 10, 6)


class _JudgeAgent:
    """Cautious people read bearish and sell light; everyone else reads bullish and holds."""

    seen: dict[str, dict] = {}
    prompts: dict[str, str] = {}

    def __init__(self, persona, **kwargs) -> None:
        self.persona = persona
        self.kwargs = kwargs

    async def run(self, payload):
        _JudgeAgent.seen[self.persona.persona_code] = payload
        _JudgeAgent.prompts[self.persona.persona_code] = self.kwargs.get("system_prompt", "")
        if not self.kwargs.get("judgement"):
            return await _agent_factory()(self.persona).run(payload)
        bearish = self.persona.archetype == "cautious_investor"
        sizes = payload["me"]["sizes"]
        decision = PersonaDecision(
            trigger="judgement", action=OrderSide.SELL if bearish else OrderSide.HOLD,
            size_pct=sizes["sell"]["light"] if bearish else 0.0, confidence=0.4,
            read="bearish" if bearish else "bullish", conviction="light", grounding_ok=True, prompt_version="019",
            evidence=[Evidence(source="market.price_change_24h_pct", value=payload["market"]["price_change_24h_pct"])],
            standing_orders=[StandingOrder(kind="stop", pct=-3.0, sell_pct=100.0)] if self.persona.persona_code == "FOMO-01" else [],
            post=None if bearish else "Holding.", journal=f"{self.persona.persona_code} decided",
        )
        digest = hashlib.sha256(build_decide_user_prompt(payload).encode()).hexdigest()
        return PersonaCallResult(decision, digest, 0.0, 1000, 100, 0.001)

    async def aclose(self):
        return None


async def test_folder_people_get_the_stack_and_the_ten_block_input(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2")
    _, days = store.runs[0]
    assert all(d.decision.prompt_version == "020" and d.model for d in days), "asked, asleep or a standing order"
    asked = [d for d in days if d.decision.order_source == "decision"]
    assert asked and all(d.decision.read for d in asked), "every asked person was judged"
    payload = _JudgeAgent.seen["CAUT-04"]
    assert list(payload) == list(DECIDE_INPUT_BLOCKS)
    assert payload["me"]["subtype"] == "regulatory_worrier" and payload["me"]["sizes"]["sell"]["light"] == 6.0
    assert payload["me"]["friends"] == {"FOMO-03": "younger brother; we argue about leverage"}
    assert payload["my_standing_orders"]["stop"]["at_pnl_pct"] == -10.7
    assert "social" not in payload, "the census chatter does not reach a judging person"
    prompt = _JudgeAgent.prompts["CAUT-04"]
    assert prompt.startswith("# Common rules") and "# Sub-type: regulatory worrier" in prompt
    assert "I teach chemistry" in prompt and "# Task: decide" in prompt
    caut = next(d for d in days if d.persona_code == "CAUT-04")
    assert caut.decision.read == "bearish" and caut.order.side == OrderSide.SELL and caut.order.executed_pct == 6.0
    assert caut.decision.trigger == "judgement" and caut.input_hash == hashlib.sha256(build_decide_user_prompt(payload).encode()).hexdigest()
    assert record.payload["n_judgement"] == 38


async def test_belief_sits_beside_the_verdict_and_never_in_it(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2")
    belief = record.payload["belief"]
    assert belief["heads_bearish"] == 11 and belief["heads_bullish"] == 38 - 11 - belief["heads_no_read"]
    assert record.belief_balance is not None and record.belief_balance > 0, "most equity read bullish"
    assert record.heads_buy == 0 and record.verdict in ("bearish", "neutral"), "the money sold or sat; belief did not vote"
    assert record.pent_up_buy_usd is not None and record.pent_up_sell_usd is not None
    [audit] = store.audits
    judged = [i for i in audit.items if i.llm_trigger == "judgement"]
    assert judged and all(i.match is not None for i in judged), "judgement rows are audited on the action"


async def test_a_requested_stop_runs_from_the_next_day(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(TUESDAY, last_change=0.1)
    await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2")
    _, days = store.runs[0]
    fomo1 = next(d for d in days if d.persona_code == "FOMO-01")
    assert [o.kind for o in fomo1.state_after.standing_orders] == ["stop"] and fomo1.state_after.standing_orders[0].pct == -3.0
    # Next day the price gaps down 4%: the person's own stop, not the yaml one, fires with no call.
    store.last, store.last_change = TUESDAY + timedelta(days=1), -4.0
    record = await chain.run_crowd_day(SYM, TUESDAY + timedelta(days=1), store, population_id="crowd-v2")
    _, days2 = store.runs[1]
    fomo1_day2 = next(d for d in days2 if d.persona_code == "FOMO-01")
    assert fomo1_day2.decision.order_source == "reflex" and fomo1_day2.decision.trigger == "stop_loss"
    assert fomo1_day2.order.side == OrderSide.SELL and fomo1_day2.order.executed_pct == 100.0
    assert record.n_reflex_orders >= 1


async def test_v1_people_keep_the_checklist(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v1")
    _, days = store.runs[0]
    assert all(d.decision.prompt_version == "018" and d.decision.read is None for d in days)
    assert record.belief_balance is None and record.payload["n_judgement"] == 0
    assert "social" in _JudgeAgent.seen["CAUT-04"] and json.loads(json.dumps(_JudgeAgent.seen["CAUT-04"]))["me"]["code"] == "CAUT-04"


async def test_a_run_on_a_stale_row_is_stored_and_says_so(monkeypatch) -> None:
    monkeypatch.setattr(chain, "PersonaAgent", _JudgeAgent)
    store = _Store(TUESDAY, last_change=0.1)
    clean = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2")
    assert not any("persona rows" in w for w in clean.warnings)
    rows = await store.fetch_personas("crowd-v2")
    caut = next(p for p in rows if p.persona_code == "CAUT-04")
    await store.upsert_personas([caut.model_copy(update={"traits": {**caut.traits, "backstory": "old introduction"}})])
    record = await chain.run_crowd_day(SYM, TUESDAY, store, population_id="crowd-v2")
    [warning] = [w for w in record.warnings if "persona rows" in w]
    assert warning.endswith("CAUT-04 (traits.backstory)") and "old introduction" not in warning
    assert len(store.runs) == 2 and _JudgeAgent.seen["CAUT-04"]["me"]["backstory"] == "old introduction"
