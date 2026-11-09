"""Tools inside the decide loop and the chain — free tier, no network.

A fake model asks for a tool, reads the result, then answers quoting it; the chain stores
the calls, a replay re-reads the stored search and never calls the searcher.
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

import app.crowd.chain as chain
from app.config.ai_settings import LLMModelServiceConfig
from app.finance.models import OrderSide
from app.infra.llm.interfaces import IChatCompletionModel, ToolTurn
from app.people.agent import PersonaAgent
from app.people.decide_service import PersonaDecideService
from app.people.models import Persona, Tools
from app.people.tools import SearchAnswer, ToolRunner, ToolSnapshot, tool_schemas
from tests.unit_tests.crowd.test_chain_reflexes import _Store
from tests.unit_tests.people.scripted_model import Scripted
from tests.unit_tests.people.test_decision_validator import PAYLOAD

pytestmark = pytest.mark.free
TUESDAY = date(2026, 10, 6)


class _ToolLLM(IChatCompletionModel):
    """First turn: call read_section; second turn: answer quoting the section."""

    def __init__(self) -> None:
        self.turns: list[list[dict]] = []

    async def create_chat_completion(self, **kwargs: Any) -> str:  # pragma: no cover
        raise AssertionError("the loop must use create_tool_turn")

    async def stream_chat_completion(self, *a, **k):  # pragma: no cover
        yield ""

    async def create_tool_turn(self, messages, tools, **kwargs) -> ToolTurn:
        self.turns.append([dict(m) for m in messages])
        if len(self.turns) == 1:
            assert any(t["function"]["name"] == "read_section" for t in tools)
            return ToolTurn(content="", tool_calls=[{"id": "c1", "name": "read_section", "arguments": {"name": "macro_economic"}}],
                            finish_reason="tool_calls", assistant_message={"role": "assistant", "content": "", "tool_calls": []})
        section = messages[-1]["content"]
        return ToolTurn(content=json.dumps({
            "evidence": [{"source": "tool_results[0]", "quote": section[:30]},
                         {"source": "market.rsi", "value": 61.23}],
            "read": "unclear", "action": "HOLD", "conviction": "light", "journal": "I read the macro page: RSI 61.23.",
        }))

    def get_last_usage(self) -> dict:
        return {"input_tokens": 500, "output_tokens": 50}


def _persona() -> Persona:
    return Persona(population_id="crowd-v2", persona_code="CAUT-04", symbol="BTCUSDT", archetype="cautious_investor",
                   model_provider="openai", model="gpt-5-mini", initial_cash_usd=1000, subtype="regulatory_worrier",
                   home_path="crowd-v2/CAUT-04")


async def test_the_decide_loop_calls_a_tool_then_answers_and_quotes_the_result() -> None:
    answer = json.dumps({
        "evidence": [{"source": "tool_results[0]", "quote": "The Fed held rates steady"}, {"source": "market.rsi", "value": 61.23}],
        "read": "unclear", "action": "HOLD", "conviction": "light", "journal": "I read the macro page: RSI 61.23.",
    })
    scripted = Scripted(("tool", "read_section", {"name": "macro_economic"}), answer)
    cfg = LLMModelServiceConfig(service=_ToolLLM(), system_prompt="", model="gpt-5-mini", max_tokens=100, response_format={"type": "json_object"})
    tools = Tools()          # read_section needs no budget
    snapshot = ToolSnapshot(day=TUESDAY, digest={"macro_economic": "The Fed held rates steady and signalled patience."},
                            prices=[], my_days=[], feed=None, tools=tools, live=False)
    runner = ToolRunner(snapshot, "CAUT-04")
    svc = PersonaDecideService(cfg, "STACK", tool_runner=runner, tool_schemas=tool_schemas(tools, has_feed=False, sections=["macro_economic"]),
                               model=scripted.model)
    agent = PersonaAgent(_persona(), service=svc, judgement=True, tool_runner=runner)
    res = await agent.run(PAYLOAD)
    assert not res.decision.is_fallback and res.decision.action == OrderSide.HOLD
    assert res.decision.evidence[0].source == "tool_results[0]", "kept as written"
    assert len(runner.calls) == 1 and runner.calls[0].tool == "read_section"
    assert "read_section" in scripted.calls[0]["tools"], "the person's tools are offered"
    assert len(scripted.calls) == 2 and scripted.calls[1]["tool_returns"][0].startswith("The Fed held rates")
    assert res.tokens_in > 0 and res.tokens_out > 0, "usage summed over the loop"


class _ToolAgent:
    """Chain-level fake: calls web_search once (if offered) then holds, quoting nothing risky."""

    searches: list[str] = []

    def __init__(self, persona, **kwargs) -> None:
        self.persona = persona
        self.runner: ToolRunner | None = kwargs.get("tool_runner")
        self.judgement = kwargs.get("judgement", False)

    async def run(self, payload):
        from app.people.agent import PersonaCallResult
        from app.people.models import PersonaDecision
        from tests.unit_tests.crowd.test_chain_audit import _agent_factory

        if not self.judgement:
            return await _agent_factory()(self.persona).run(payload)
        if self.runner is not None and self.runner.snap.tools and self.runner.snap.tools.web_search:
            out = await self.runner.call("web_search", {"query": f"bitcoin {self.persona.persona_code}"})
            _ToolAgent.searches.append(out[:40])
        decision = PersonaDecision(trigger="judgement", action=OrderSide.HOLD, read="unclear", conviction="light",
                                   grounding_ok=True, prompt_version="019", journal="held")
        return PersonaCallResult(decision, "h" * 64, 0.0, 10, 1, 0.0001)

    async def aclose(self):
        return None


class _ToolStore(_Store):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tool_calls: list = []
        self.days_history: list = []

    async def fetch_population_days(self, population_id, symbol):
        return [d for _, days in self.runs for d in days]

    async def append_persona_tool_calls(self, calls):
        self.tool_calls.extend(calls)

    async def fetch_persona_tool_calls(self, population_id, symbol, day):
        return [c for c in self.tool_calls if c.simulation_date == day]


async def test_live_searches_are_stored_and_a_replay_reads_them_without_searching(monkeypatch) -> None:
    calls: list[str] = []

    async def fake_search(query: str, topic: str, ladder: list[str], day) -> SearchAnswer:
        calls.append(query)
        return SearchAnswer(provider=ladder[0], cost_usd=0.008,
                            results=[{"title": "T", "url": "u", "published_date": "2026-10-05T12:00:00Z", "content": "c"}])

    monkeypatch.setattr(chain, "PersonaAgent", _ToolAgent)
    monkeypatch.setattr(chain, "_live_searcher", lambda: fake_search)
    monkeypatch.setattr(chain, "run_mode", lambda day: "live")
    store = _ToolStore(TUESDAY, last_change=0.1)
    record = await chain.run_crowd_day("BTCUSDT", TUESDAY, store, population_id="crowd-v2", narrate=False)
    searchers = {p.persona_code for p in store.personas if (p.traits.get("tools") or {}).get("web_search")}
    assert searchers and calls, "the people with a search budget searched"
    stored = [c for c in store.tool_calls if c.tool == "web_search"]
    assert {c.persona_code for c in stored} <= searchers and all(c.run_id == record.run_id and c.simulation_date == TUESDAY for c in stored)
    assert record.payload["n_searches"] == len([c for c in stored if c.ok]) == len(calls)
    assert record.payload["n_tool_calls"] >= len(calls)
    _, days = store.runs[0]
    assert sum(d.n_tool_calls for d in days) == record.payload["n_tool_calls"]
    assert record.cost_usd >= len(calls) * 0.008, "searches cost money and the run says so"
    # Each person's own source comes first in their ladder and is stored.
    own = {p.persona_code: chain.tools_of(p).web_search.provider for p in store.personas if p.persona_code in searchers}
    assert all(c.provider == own[c.persona_code] for c in stored if c.ok)
    assert len(set(own.values())) > 1, "the crowd-v2 searchers do not all share one source"

    # Replay of the same day: stored results come back, the searcher is never called.
    calls.clear()
    monkeypatch.setattr(chain, "run_mode", lambda day: "replay")
    monkeypatch.setattr(chain, "_live_searcher", lambda: (_ for _ in ()).throw(AssertionError("a replay must not build a searcher")))
    replay = await chain.run_crowd_day("BTCUSDT", TUESDAY, store, population_id="crowd-v2", narrate=False)
    assert calls == [] and replay.mode == "replay"
    replayed = [c for c in store.tool_calls if c.run_id == replay.run_id and c.tool == "web_search"]
    assert replayed and all(c.ok for c in replayed) and all(json.loads(c.result)[0]["title"] == "T" for c in replayed)
    assert replay.payload["n_searches"] == len(replayed)
