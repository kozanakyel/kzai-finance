"""Read-only tools, budgets and the replay rule for search (plan 019 stage 4) — free tier."""
from __future__ import annotations

import json
from datetime import date, timedelta
from uuid import uuid4

import pytest

from ai.agents.simulation.persona_tools import (
    CROWD_SEARCH_CAP_PER_DAY,
    MAX_TOOL_CALLS,
    SearchAnswer,
    SearchBudget,
    ToolRunner,
    ToolSnapshot,
    filter_search_results,
    tool_schemas,
)
from core.domain.crowd import OrderSide, PersonaDayRecord, PersonaDecision, PersonaOrder, PersonaState
from core.domain.entities import DailyPrice
from core.domain.persona_home import Tools

pytestmark = pytest.mark.free
DAY = date(2026, 10, 2)


def _prices(n: int = 40) -> list[DailyPrice]:
    rows, close = [], 80_000.0
    for i in range(n, -1, -1):
        change = 1.0 if i % 2 else -0.5
        close *= 1 + change / 100
        d = DAY - timedelta(days=i - 5)      # runs five days past DAY so "5 days later" exists
        rows.append(DailyPrice(date=d, open=close, high=close, low=close, close=close, volume=1, price_change_pct=change, volatility=1))
    return rows


def _trade(day: date, side: OrderSide, usd: float, price: float) -> PersonaDayRecord:
    st = PersonaState(cash_usd=1.0, btc_units=0.0, equity_usd=1.0)
    return PersonaDayRecord(run_id=uuid4(), population_id="p", persona_code="X", symbol="BTCUSDT", simulation_date=day,
                            archetype="x", model="m", state_before=st, decision=PersonaDecision(action=side),
                            order=PersonaOrder(side=side, usd=usd, price=price), state_after=st)


def _snapshot(**over) -> ToolSnapshot:
    base = dict(
        day=DAY, digest={"macro_economic": "The Fed held rates. " * 20, "social_pulse": None},
        prices=_prices(), my_days=[_trade(DAY - timedelta(days=10), OrderSide.BUY, 500.0, 79_000.0),
                                   _trade(DAY - timedelta(days=3), OrderSide.SELL, -200.0, 81_000.0)],
        feed=[{"from": "FOMO-03", "text": "Adding.", "when": "round A"}],
        tools=Tools(web_search={"per_day": 1, "topic": "news"}, read_section=1, price_history=1), live=True,
    )
    base.update(over)
    return ToolSnapshot(**base)


def test_schemas_follow_the_persons_budget() -> None:
    names = [s["function"]["name"] for s in tool_schemas(Tools(read_section=2), has_feed=False)]
    assert names == ["read_section", "my_history"]
    names = [s["function"]["name"] for s in tool_schemas(_snapshot().tools, has_feed=True)]
    assert names == ["read_section", "price_history", "my_history", "read_feed", "web_search"]
    assert tool_schemas(None, True) == []


async def test_snapshot_tools_read_only_the_snapshot_and_respect_budgets() -> None:
    runner = ToolRunner(_snapshot(), "X")
    section = await runner.call("read_section", {"name": "macro_economic"})
    assert section.startswith("The Fed held rates.")
    assert "no read_section budget" in await runner.call("read_section", {"name": "social_pulse"})
    history = json.loads(await runner.call("price_history", {"days": 5}))
    assert len(history["days"]) == 5 and history["days"][-1]["date"] == DAY.isoformat() and history["rsi_14"] is not None
    assert "no price_history budget" in await runner.call("price_history", {"days": 5})
    assert len(runner.calls) == 4 and [c.ok for c in runner.calls] == [True, False, True, False]
    other = ToolRunner(_snapshot(tools=Tools(read_section=2)), "X")
    assert "empty today" in await other.call("read_section", {"name": "social_pulse"})
    mine = json.loads(await other.call("my_history", {"n": 5}))
    assert [t["side"] for t in mine] == ["BUY", "SELL"] and mine[0]["price_5d_later"] is not None
    assert "FOMO-03" in await other.call("read_feed", {})
    assert all(c.population_id == "" for c in other.calls), "the chain fills run, persona and day in"


async def test_the_loop_is_capped_and_unknown_tools_are_refused() -> None:
    runner = ToolRunner(_snapshot(tools=Tools(read_section=5)), "X")
    for _ in range(MAX_TOOL_CALLS):
        await runner.call("my_history", {"n": 1})
    refused = await runner.call("my_history", {"n": 1})
    assert refused.startswith("refused: you have used your 4 tool calls")
    assert "unknown tool" in await ToolRunner(_snapshot(), "X").call("teleport", {})


async def test_live_search_filters_by_publication_and_replay_never_searches() -> None:
    calls: list[tuple[str, str, list[str], date]] = []

    async def searcher(query: str, topic: str, ladder: list[str], day: date) -> SearchAnswer:
        calls.append((query, topic, ladder, day))
        return SearchAnswer(provider="keenable", cost_usd=0.004, results=[
            {"title": "Old", "url": "u1", "published_date": "2026-10-01T10:00:00Z", "content": "before"},
            {"title": "New", "url": "u2", "published_date": "2026-10-03T01:00:00Z", "content": "after"},
            {"title": "Undated", "url": "u3", "content": "unknown"},
        ])

    budget = SearchBudget(cap=1)
    live = ToolRunner(_snapshot(searcher=searcher, search_budget=budget), "X")
    out = json.loads(await live.call("web_search", {"query": "ETF flows"}))
    assert [r["title"] for r in out] == ["Old"] and calls == [("ETF flows", "news", ["tavily", "tinyfish", "keenable"], DAY)]
    assert live.calls[-1].n_dropped_after_close == 2
    assert live.calls[-1].cost_usd == 0.004 and live.calls[-1].provider == "keenable", "the real cost and source are stored"
    # The person's own budget is one search; the crowd cap is also spent.
    assert "no web_search budget" in await live.call("web_search", {"query": "again"})
    other = ToolRunner(_snapshot(searcher=searcher, search_budget=budget), "Y")
    assert "crowd's search budget" in await other.call("web_search", {"query": "x"})
    assert len(calls) == 1
    # Replay: stored results come back, a new query is unavailable, the searcher is never called.
    replay = ToolRunner(_snapshot(live=False, searcher=searcher, stored_searches={"etf flows": out}), "X")
    assert json.loads(await replay.call("web_search", {"query": "ETF Flows"})) == out
    assert "unavailable on a replay" in await replay.call("web_search", {"query": "something new"}) or "budget" in await replay.call("web_search", {"query": "something new"})
    assert len(calls) == 1
    kept, dropped = filter_search_results([{"published_date": "2026-10-02"}, {"published_date": "bad"}], DAY)
    assert len(kept) == 1 and dropped == 1
    assert CROWD_SEARCH_CAP_PER_DAY == 25
