"""Read-only tools, no daily budget, and the replay rule for search — free tier."""
from __future__ import annotations

import json
from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.finance.models import Order, OrderSide, WalletState
from app.market.models import DailyPrice
from app.people.models import PersonaDayRecord, PersonaDecision, Tools
from app.people.tools import (
    LOOP_GUARD,
    SearchAnswer,
    SearchBudget,
    ToolRunner,
    ToolSnapshot,
    label_search_results,
    paper_sections,
    tool_schemas,
)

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
    st = WalletState(cash_usd=1.0, units=0.0, equity_usd=1.0)
    return PersonaDayRecord(run_id=uuid4(), population_id="p", persona_code="X", symbol="BTCUSDT", simulation_date=day,
                            archetype="x", model="m", state_before=st, decision=PersonaDecision(action=side),
                            order=Order(side=side, usd=usd, price=price), state_after=st)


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


SECTIONS = ["front_page", "macro_economic", "regulatory_political", "geopolitical_global", "markets",
            "coin_news", "market_analysis", "technical_trading", "social_pulse"]


def test_schemas_follow_the_persons_budget_and_the_paper_is_open_to_everyone() -> None:
    names = [s["function"]["name"] for s in tool_schemas(Tools(), has_feed=False, sections=SECTIONS)]
    assert names == ["read_section", "my_history", "open_notebook"], "read_section needs no budget"
    names = [s["function"]["name"] for s in tool_schemas(_snapshot().tools, has_feed=True, sections=SECTIONS)]
    assert names == ["read_section", "price_history", "my_history", "read_feed", "web_search", "open_notebook"]
    assert [s["function"]["name"] for s in tool_schemas(None, True, sections=SECTIONS)] == ["read_section", "open_notebook"],         "a person with no tools block can still open the paper"
    assert [s["function"]["name"] for s in tool_schemas(Tools(read_section=2), True)] == ["my_history", "read_feed", "open_notebook"],         "no paper today, nothing to open"
    assert [s["function"]["name"] for s in tool_schemas(None, True)] == ["open_notebook"], "everyone has their notebook"
    schema = tool_schemas(None, False, sections=SECTIONS)[0]["function"]
    assert all(name in schema["description"] for name in SECTIONS), "the description names every section of the day"
    assert schema["parameters"]["properties"]["name"]["enum"] == SECTIONS
    assert paper_sections({"front_page": "Headlines.", "markets": None, "coin_news": "BTC."}) == ["front_page", "coin_news"]


async def test_read_section_has_no_daily_limit() -> None:
    runner = ToolRunner(_snapshot(tools=None), "X")
    for _ in range(25):
        assert (await runner.call("read_section", {"name": "macro_economic"})).startswith("The Fed held rates.")
    assert all(c.ok for c in runner.calls)


async def test_snapshot_tools_read_only_the_snapshot_with_no_daily_budget() -> None:
    runner = ToolRunner(_snapshot(), "X")
    section = await runner.call("read_section", {"name": "macro_economic"})
    assert section.startswith("The Fed held rates.")
    assert "is empty today" in await runner.call("read_section", {"name": "social_pulse"}), "a second read is not refused"
    history = json.loads(await runner.call("price_history", {"days": 5}))
    assert len(history["days"]) == 5 and history["days"][-1]["date"] == DAY.isoformat() and history["rsi_14"] is not None
    assert '"n": 5' in await runner.call("price_history", {"days": 5}), "a second look at prices is not refused"
    assert len(runner.calls) == 4 and all(c.ok for c in runner.calls), "no call is refused for budget"
    other = ToolRunner(_snapshot(tools=Tools(read_section=2)), "X")
    assert "empty today" in await other.call("read_section", {"name": "social_pulse"})
    mine = json.loads(await other.call("my_history", {"n": 5}))
    assert [t["side"] for t in mine] == ["BUY", "SELL"] and mine[0]["price_5d_later"] is not None
    assert "FOMO-03" in await other.call("read_feed", {})
    assert all(c.population_id == "" for c in other.calls), "the chain fills run, persona and day in"


async def test_only_a_runaway_loop_is_stopped_and_unknown_tools_are_refused() -> None:
    runner = ToolRunner(_snapshot(tools=Tools(read_section=5)), "X")
    for _ in range(LOOP_GUARD):
        assert not (await runner.call("my_history", {"n": 1})).startswith("refused")
    assert (await runner.call("my_history", {"n": 1})) == "refused: answer now"
    assert "unknown tool" in await ToolRunner(_snapshot(), "X").call("teleport", {})


async def test_live_search_keeps_every_result_with_its_date_and_replay_never_searches() -> None:
    calls: list[tuple[str, str, list[str], date]] = []

    async def searcher(query: str, topic: str, ladder: list[str], day: date) -> SearchAnswer:
        calls.append((query, topic, ladder, day))
        return SearchAnswer(provider="keenable", cost_usd=0.004, results=[
            {"title": "Old", "url": "u1", "published_date": "2026-10-01T10:00:00Z", "content": "before"},
            {"title": "New", "url": "u2", "published_date": "2026-10-03T01:00:00Z", "content": "after"},
            {"title": "Undated", "url": "u3", "content": "unknown"},
        ])

    budget = SearchBudget()
    live = ToolRunner(_snapshot(searcher=searcher, search_budget=budget), "X")
    out = json.loads(await live.call("web_search", {"query": "ETF flows"}))
    assert [r["title"] for r in out] == ["Old", "New", "Undated"]
    assert out[2]["published_date"] == "date unknown" and calls == [("ETF flows", "news", ["tavily", "tinyfish", "keenable"], DAY)]
    assert live.calls[-1].cost_usd == 0.004 and live.calls[-1].provider == "keenable", "the real cost and source are stored"
    # No daily cap: a second search by the same person and one by someone else both run.
    assert not (await live.call("web_search", {"query": "again"})).startswith("refused")
    other = ToolRunner(_snapshot(searcher=searcher, search_budget=budget), "Y")
    assert not (await other.call("web_search", {"query": "x"})).startswith("refused")
    assert len(calls) == 3
    # Replay: stored results come back, a new query is unavailable, the searcher is never called.
    replay = ToolRunner(_snapshot(live=False, searcher=searcher, stored_searches={"etf flows": out}), "X")
    assert json.loads(await replay.call("web_search", {"query": "ETF Flows"})) == out
    assert "unavailable on a replay" in await replay.call("web_search", {"query": "something new"}) or "budget" in await replay.call("web_search", {"query": "something new"})
    assert len(calls) == 3
    kept = label_search_results([{"published_date": "2026-10-02"}, {"published_date": "bad"}])
    assert [k["published_date"] for k in kept] == ["2026-10-02T00:00:00+00:00", "date unknown"]



async def test_the_notebook_opens_my_own_past_days_whole_and_never_today() -> None:
    from datetime import timedelta

    snap = _snapshot()
    runner = ToolRunner(snap, "X")
    first = min(d.simulation_date for d in snap.my_days)
    out = json.loads(await runner.call("open_notebook", {"from_date": first.isoformat(), "to_date": snap.day.isoformat()}))
    assert [d["date"] for d in out] == sorted(d.simulation_date.isoformat() for d in snap.my_days if d.simulation_date < snap.day)
    assert {"journal", "read", "read_note", "action", "usd", "price"} <= set(out[0])
    assert "YYYY-MM-DD" in await runner.call("open_notebook", {"from_date": "last week", "to_date": "now"})
    empty = await runner.call("open_notebook", {"from_date": (first - timedelta(days=30)).isoformat(),
                                                 "to_date": (first - timedelta(days=20)).isoformat()})
    assert "nothing in my notebook" in empty
