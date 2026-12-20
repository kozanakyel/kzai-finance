"""Kirke Studio: a turn streams over SSE and is kept with its cost; the memory index reaches the instructions;
cards come back as tool results; files are served only behind the login and only from Studio runs; the
month's budget picks the mode; long chats are compacted; the login checks the Access JWT. Scripted models,
no paid call."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, ToolReturnPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel
from sqlalchemy import text

from app.agents.registry import build_agent
from app.config.settings import settings
from app.infra.db.models import ConversationMessage, Run
from app.infra.db.session import session
from app.infra.storage.memory import MemoryStore
from app.studio import app as studio_app
from app.studio import auth, budget, history, memory, turn
from app.workflows.agentic import common


@pytest.fixture
def studio(monkeypatch):
    async def nothing():
        return None

    async def no_days():
        return []

    for module in (common, turn):
        monkeypatch.setattr(module, "sync_days", nothing)
        monkeypatch.setattr(module, "load_days", no_days)
    monkeypatch.setattr(settings, "studio_dev_no_auth", True)
    monkeypatch.setattr(settings, "studio_scope_guard", "off")     # the gate has its own tests (test_studio_scope.py)
    files = MemoryStore()
    monkeypatch.setitem(studio_app._store, "files", files)
    return files


@pytest.fixture
async def clean():
    from app.studio import members

    async with session() as db:
        await db.execute(text("TRUNCATE memory_items, conversation_summaries, conversation_messages, conversations, evidence, runs, "
                              "research_sources, research_notes, studio_members RESTART IDENTITY CASCADE"))
    members._OWNER.update(id=None, email=None)
    members.current_id.set(None)


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=studio_app.app), base_url="http://studio.test")


def user_message(text_: str, mid: str = "u1") -> dict:
    return {"trigger": "submit-message", "id": "chat", "messages": [{"id": mid, "role": "user", "parts": [{"type": "text", "text": text_}]}]}


def sse_events(body: str) -> list[dict]:
    out = []
    for line in body.splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            out.append(json.loads(line[6:]))
    return out


def scripted(script) -> FunctionModel:
    """A FunctionModel that also streams: the script's response, sent as deltas."""

    async def stream(messages, info):
        response = script(messages, info)
        calls = {}
        for i, part in enumerate(response.parts):
            if isinstance(part, TextPart):
                yield part.content
            elif isinstance(part, ToolCallPart):
                calls[i] = DeltaToolCall(name=part.tool_name, json_args=json.dumps(part.args), tool_call_id=f"call_{i}")
        if calls:
            yield calls

    return FunctionModel(script, stream_function=stream)


def _prompts(messages) -> list[str]:
    return [p.content for m in messages if isinstance(m, ModelRequest) for p in m.parts if isinstance(p, UserPromptPart)]


async def test_a_turn_streams_keeps_cards_memory_and_cost(studio, clean):
    seen: list[dict] = []

    def script(messages, info: AgentInfo) -> ModelResponse:
        seen.append({"prompts": _prompts(messages), "instructions": info.instructions or ""})
        last = messages[-1]
        returned = {p.tool_name for p in last.parts if isinstance(p, ToolReturnPart)}
        if "remember" in returned:
            return ModelResponse(parts=[TextPart("Kept, and the figures are on the board.")])
        if any(isinstance(p, UserPromptPart) for p in last.parts) and len(_prompts(messages)) == 1:
            return ModelResponse(parts=[
                ToolCallPart("remember", {"text": "Ugur wants short answers", "kind": "preference", "tags": ["style"]}),
                ToolCallPart("stats", {"items": [{"label": "Panic share", "value": "64%", "evidence": "E1"}]}),
                ToolCallPart("plot", {"title": "Net flow", "series": [{"name": "panic", "points": [{"x": "2026-12-01", "y": -2.0},
                                                                                               {"x": "2026-12-02", "y": 1.5}],
                                                                     "evidence": "E1"}]}),
            ])
        return ModelResponse(parts=[TextPart(f"second turn, {len(_prompts(messages))} owner messages")])

    with build_agent("kirke").override(model=scripted(script)):
        async with client() as c:
            chat_id = (await c.post("/api/conversations", json={})).json()["id"]
            r = await c.post(f"/api/chat/{chat_id}", json=user_message("Remember: short answers. Who sold?"))
            assert r.status_code == 200, r.text
            events = sse_events(r.text)
            r2 = await c.post(f"/api/chat/{chat_id}", json=user_message("And now?", "u2"))
            events2 = sse_events(r2.text)
            ui = (await c.get(f"/api/conversations/{chat_id}/messages")).json()
            status = (await c.get("/api/status")).json()

    kinds = [e["type"] for e in events]
    assert "text-delta" in kinds and "tool-output-available" in kinds
    cards = [e["output"]["card"] for e in events if e["type"] == "tool-output-available"]
    assert set(cards) == {"memory", "stats", "plot"}
    turn_data = next(e for e in events if e["type"] == "data-turn")["data"]
    assert turn_data["turn"] == 1 and turn_data["mode"] == "normal"
    assert next(e for e in events2 if e["type"] == "data-turn")["data"]["turn"] == 2
    assert "second turn, 2 owner messages" in "".join(e.get("delta", "") for e in events2 if e["type"] == "text-delta")
    assert "Ugur wants short answers" in seen[-1]["instructions"]      # the memory index reaches the next turn
    assert [m["role"] for m in ui if m["role"] == "user"] == ["user", "user"] and ui[0]["role"] == "user"
    assert any(p["type"].startswith("tool-") for m in ui for p in m["parts"])
    assert status["memory_items"] == 1 and status["budget"]["mode"] == "normal"
    async with session() as db:
        costs = (await db.scalars(text("SELECT cost FROM conversation_messages ORDER BY seq"))).all()
    assert len(costs) == 2 and all(c["mode"] == "normal" for c in costs)


async def test_files_are_served_only_from_studio_runs(studio, clean):
    async with session() as db:
        studio_run = Run(kind="studio", status="studio", secret="s", prompt_version="t")
        weekly = Run(kind="weekly", status="draft", secret="w", prompt_version="t")
        db.add_all([studio_run, weekly])
        await db.flush()
        sid, wid = studio_run.id, weekly.id
    await studio.put(f"runs/{sid}/studio/1/f1.1-flows.csv", b"day,usd\n1,2\n", "text/csv")
    await studio.put(f"runs/{wid}/charts/c1.svg", b"<svg/>", "image/svg+xml")
    async with client() as c:
        ok = await c.get(f"/api/files/runs/{sid}/studio/1/f1.1-flows.csv")
        weekly_chart = await c.get(f"/api/files/runs/{wid}/charts/c1.svg")
        odd = await c.get("/api/files/runs/1/../../etc/passwd")
    assert ok.status_code == 200 and ok.text.startswith("day,usd") and "attachment" in ok.headers["content-disposition"]
    assert weekly_chart.status_code == 404 and odd.status_code == 404


async def test_memory_index_search_and_forget(clean):
    a = await memory.remember("Panic sellers sold before the 12 Dec drop (E31)", "finding", tags=["kzai", "panic"])
    await memory.remember("Ugur prefers Turkish replies", "preference")
    await memory.remember("Herding test on FOMO traders is still open", "hypothesis", tags=["herding"])
    index = await memory.index_items()
    assert index[0]["kind"] == "preference"                          # decisions and preferences lead the index
    assert [m["id"] for m in await memory.search("panic")] == [a["id"]]
    assert [m["kind"] for m in await memory.search("herding")] == ["hypothesis"]   # a tag matches too
    assert await memory.forget(a["id"]) and await memory.search("panic") == []
    with pytest.raises(ValueError):
        await memory.remember("x", "opinion")


async def test_budget_modes_follow_the_month(clean, monkeypatch):
    monkeypatch.setattr(settings, "studio_monthly_budget_usd", 20.0)
    assert [budget.mode_for(x) for x in (0, 13.9, 14.0, 19.0, 20.0)] == ["normal", "normal", "eco", "deepseek", "stop"]
    assert budget.model_for("studio", "normal") == "anthropic:claude-sonnet-5-5"
    assert budget.model_for("studio", "eco") == "anthropic:claude-haiku-5-5"
    assert budget.model_for("research", "deepseek") == budget.model_for("studio", "stop") == "chain:after-budget"
    async with session() as db:
        db.add(Run(kind="weekly", status="published", secret="a", prompt_version="t", cost={"total_usd": 15.0}))
        old = Run(kind="weekly", status="published", secret="b", prompt_version="t", cost={"total_usd": 9.0},
                  created_at=datetime(2020, 1, 5, tzinfo=timezone.utc))
        db.add(old)
    current = await budget.current()
    assert current.spent["runs"] == 15.0 and current.mode == "eco"


async def test_long_chats_are_compacted(studio, clean, monkeypatch):
    chat_id = await turn.new_conversation(store_=studio)
    from app.conversation import store

    for i in range(1, 9):
        await store.append(chat_id, [ModelRequest(parts=[UserPromptPart(f"question {i} " + "x" * 400)]),
                                     ModelResponse(parts=[TextPart(f"answer {i}")])], cost={"total_usd": 0.01})
    assert await history.compact(chat_id) is None                    # far below the threshold
    monkeypatch.setattr(history, "build_model", lambda key: FunctionModel(lambda m, i: ModelResponse(parts=[TextPart("SUMMARY")])))
    done = await history.compact(chat_id, keep_turns=3, force=True)
    assert done["upto_seq"] == 5
    loaded = await history.load(chat_id)
    assert loaded.summary == "SUMMARY" and loaded.summary_upto == 5
    assert _prompts(loaded.messages)[0].startswith("question 6")


async def test_login_checks_the_access_token(monkeypatch, clean):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(settings, "cf_access_team_domain", "kzai.cloudflareaccess.com")
    monkeypatch.setattr(settings, "cf_access_aud", "aud-1")
    monkeypatch.setattr(settings, "studio_owner_email", "owner@example.com")
    monkeypatch.setattr(settings, "studio_dev_no_auth", False)

    async def keys():
        return {"k1": key.public_key()}

    monkeypatch.setattr(auth, "_public_keys", keys)

    def token(email: str, aud: str = "aud-1", exp: int = 300) -> str:
        claims = {"email": email, "aud": aud, "iss": "https://kzai.cloudflareaccess.com", "exp": int(time.time()) + exp}
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})

    assert await auth.verify_token(token("Owner@example.com")) == "owner@example.com"
    assert await auth.verify_token(token("someone@example.com")) == "someone@example.com"   # Studio's table decides who is in
    for bad in (token("owner@example.com", aud="other"), token("owner@example.com", exp=-60)):
        with pytest.raises(PermissionError):
            await auth.verify_token(bad)
    async with client() as c:
        assert (await c.get("/api/status")).status_code == 401
        assert (await c.get("/api/status", headers={"Cf-Access-Jwt-Assertion": token("someone@example.com")})).status_code == 403
        assert (await c.get("/api/health")).status_code == 200


async def test_stop_mode_turns_research_off(studio, clean):
    from pydantic_ai import RunContext
    from pydantic_ai.models.test import TestModel
    from pydantic_ai.usage import RunUsage

    from app.studio import tools

    chat_id = await turn.new_conversation(store_=studio)
    prepared = await turn.prepare(chat_id, store_=studio, sync=False)
    prepared.state.studio["mode"] = "stop"
    ctx = RunContext(deps=prepared.state, model=TestModel(), usage=RunUsage())
    result = await tools.research(ctx, "find papers")
    assert result["ok"] is False and "stop" in result["error"]
    prepared.state.studio["mode"] = "deepseek"
    assert "deepseek" in (await tools.research(ctx, "find papers"))["error"]
    made = await tools.write_file(ctx, "flows.csv", "day,usd\n1,2\n")
    assert made["ok"] and made["url"].startswith(f"/api/files/runs/{prepared.state.run_id}/studio/{chat_id}/")
    assert (await tools.write_file(ctx, "../x.sh", "rm"))["ok"] is False


async def test_the_agents_activity_streams_with_the_answer(studio, clean):
    """Kirke's own steps and the KZAI sub-agent's steps arrive as data-activity events while the turn runs,
    and the turn keeps the totals per agent."""

    def kirke(messages, info: AgentInfo) -> ModelResponse:
        if any(isinstance(p, ToolReturnPart) for p in messages[-1].parts):
            return ModelResponse(parts=[TextPart("Panic sold.")], model_name="claude-sonnet-5-5")
        return ModelResponse(parts=[ToolCallPart("ask_kzai", {"brief": "Who sold on 2026-12-11?"})], model_name="claude-sonnet-5-5")

    def kzai(messages, info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"answer": "Panic sold [E1].", "evidence": ["E1"]})],
                             model_name="claude-haiku-5-5")

    with build_agent("kirke").override(model=scripted(kirke)), build_agent("kzai").override(model=FunctionModel(kzai)):
        async with client() as c:
            chat_id = (await c.post("/api/conversations", json={})).json()["id"]
            r = await c.post(f"/api/chat/{chat_id}", json=user_message("Who sold?"))
    events = sse_events(r.text)
    activity = [e["data"] for e in events if e["type"] == "data-activity"]
    seen = {(a["agent"], a["kind"]) for a in activity}
    assert {("kirke", "agent-start"), ("kirke", "model-done"), ("kirke", "tool-start"), ("kzai", "agent-start"),
            ("kzai", "model-done"), ("kzai", "agent-done"), ("kirke", "tool-done")} <= seen, seen
    tool = next(a for a in activity if a["kind"] == "tool-start")
    assert tool["tool"] == "ask_kzai" and "2026-12-11" in tool["text"]
    kz = next(a for a in activity if a["agent"] == "kzai" and a["kind"] == "model-done")
    assert kz["model"] and kz["tokens_in"] > 0
    # the feed is in order and ends before the turn's summary
    assert [a["n"] for a in activity] == sorted(a["n"] for a in activity)
    done = next(e["data"] for e in events if e["type"] == "data-turn")
    agents = {a["agent"]: a for a in done["activity"]["agents"]}
    assert set(agents) == {"kirke", "kzai"} and agents["kzai"]["requests"] == 1 and agents["kirke"]["tools"] == 1
    assert done["budget"]["model"] and done["activity"]["tokens_in"] > 0


def test_a_response_model_finds_its_price():
    from app.studio.activity import price_key

    assert price_key("claude-haiku-5-5", "anthropic") == "anthropic:claude-haiku-5-5"
    assert price_key("deepseek-flash", "openai") == "deepseek:deepseek-flash"
    assert price_key("function:x:", None) is None


def test_series_on_different_axes_get_their_own_charts():
    from app.studio.tools import same_axis
    from app.studio.types import Point, Series

    days = Series(name="Net flow per day", points=[Point(x="2026-12-12", y=1.0), Point(x="2026-12-13", y=-2.0)])
    more_days = Series(name="BTC", points=[Point(x="2026-12-13", y=44000.0)])
    kinds = Series(name="Net flow by temperament", points=[Point(x="FOMO traders", y=-28.0), Point(x="Whales", y=9.0)])
    groups = same_axis([days, kinds, more_days])
    assert [[s.name for s in g] for g in groups] == [["Net flow per day", "BTC"], ["Net flow by temperament"]]


def test_the_research_agent_keeps_only_its_newest_results_whole():
    from pydantic_ai.messages import ModelRequest, ToolReturnPart

    from app.studio.research import SHORT_CHARS, shorten_old_results

    msgs = [ModelRequest(parts=[ToolReturnPart(tool_name="read_page", content="x" * 5000, tool_call_id=f"c{i}")]) for i in range(4)]
    shorten_old_results(msgs)
    sizes = [len(m.parts[0].content) for m in msgs]
    assert sizes[0] < SHORT_CHARS + 100 and sizes[1] < SHORT_CHARS + 100 and sizes[2:] == [5000, 5000]


async def test_the_research_agent_answers_once_it_has_read_enough():
    from pydantic_ai import Agent
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models.function import AgentInfo, FunctionModel

    from app.studio.research import FinishNow

    offered: list[list[str]] = []

    def model(messages, info: AgentInfo) -> ModelResponse:
        offered.append([t.name for t in info.function_tools])
        if info.function_tools:
            return ModelResponse(parts=[ToolCallPart("search", {"q": "herding"})])
        return ModelResponse(parts=[TextPart("done")])

    agent = Agent(FunctionModel(model), capabilities=[FinishNow(at=1)])

    @agent.tool_plain
    def search(q: str) -> str:
        return "a result " * 50

    out = await agent.run("find papers")
    assert out.output == "done" and offered[0] == ["search"] and offered[-1] == []


def _chain(*models):
    from app.infra.llm import chain

    chain.reset()
    return chain.build_chain("test", list(models))


async def test_the_chain_moves_on_at_once_and_names_who_answered(monkeypatch):
    from pydantic_ai import Agent
    from pydantic_ai.exceptions import ModelHTTPError
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models.function import FunctionModel

    from app.infra.llm import chain
    from app.infra.llm.models import RunCost

    calls: list[str] = []

    def busy(messages, info):
        calls.append("busy")
        raise ModelHTTPError(429, "busy", body={"error": "rate limited"})

    def broken(messages, info):
        calls.append("broken")
        return ModelResponse(parts=[ToolCallPart("no_such_tool", {"x": 1})])

    def good(messages, info):
        calls.append("good")
        return ModelResponse(parts=[TextPart("answer")])

    model = _chain(("openrouter-free:z-ai/glm-5.3:free", FunctionModel(busy)),
                   ("respan:meta/muse-ember-1.1", FunctionModel(broken)),
                   ("respan:respan/deepseek-v4.1-flash-1214", FunctionModel(good)))
    monkeypatch.setattr(chain, "_count_free", _no_count)
    result = await Agent(model).run("hi")
    assert result.output == "answer" and calls == ["busy", "broken", "good"]
    assert result.all_messages()[-1].model_name == "respan/deepseek-v4.1-flash-1214"
    assert chain.resting("openrouter-free:z-ai/glm-5.3:free") and chain.resting("respan:meta/muse-ember-1.1")

    calls.clear()
    await Agent(model).run("again")
    assert calls == ["good"]             # the two that failed rest; no call is made to them

    cost = RunCost()
    usd = cost.add_run("kirke", "chain:test", result.usage, result.new_messages())
    assert cost.runs[0]["answered_by"] == ["respan/deepseek-v4.1-flash-1214"] and usd >= 0


async def _no_count(**_):
    return None


async def test_the_chain_skips_the_free_models_near_the_daily_limit(monkeypatch):
    from pydantic_ai import Agent
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.models.function import FunctionModel

    from app.config.settings import settings
    from app.infra.llm import chain

    calls: list[str] = []

    def free(messages, info):
        calls.append("free")
        return ModelResponse(parts=[TextPart("free")])

    def paid(messages, info):
        calls.append("paid")
        return ModelResponse(parts=[TextPart("paid")])

    model = _chain(("openrouter-free:z-ai/glm-5.3:free", FunctionModel(free)), ("respan:meta/muse-ember-1.1", FunctionModel(paid)))

    async def near_limit():
        return settings.openrouter_free_skip_at

    monkeypatch.setattr(chain, "free_used", near_limit)
    assert (await Agent(model).run("hi")).output == "paid" and calls == ["paid"]


def test_a_broken_tool_call_is_seen():
    from pydantic_ai.messages import ModelResponse, ToolCallPart
    from pydantic_ai.models import ModelRequestParameters
    from pydantic_ai.tools import ToolDefinition

    from app.infra.llm.chain import broken_tool_call

    params = ModelRequestParameters(function_tools=[ToolDefinition(name="candles")])
    assert broken_tool_call(ModelResponse(parts=[ToolCallPart("candles", '{"limit": 5}')]), params) is None
    assert "not JSON" in broken_tool_call(ModelResponse(parts=[ToolCallPart("candles", '{"limit": ')]), params)
    assert "unknown" in broken_tool_call(ModelResponse(parts=[ToolCallPart("candle", "{}")]), params)


async def test_the_free_request_count_is_kept_per_day(clean):
    from app.infra.llm import chain

    chain.reset()
    before = await chain.free_used()
    await chain._count_free()
    await chain._count_free()
    chain.reset()
    assert await chain.free_used() == before + 2


def test_grep_returns_only_the_matching_lines():
    from app.studio.sources import grep_text

    text = "\n".join(f"line {i}" for i in range(100)) + "\nThe herding coefficient was 0.42 in the FOMO group\nend"
    hits = grep_text(text, r"herding|FOMO")
    assert hits == ["100: line 99", "101: The herding coefficient was 0.42 in the FOMO group", "102: end"]


async def test_a_page_goes_to_the_store_and_only_passages_reach_the_agent(studio, clean, monkeypatch):
    from pydantic_ai import RunContext
    from pydantic_ai.messages import ModelResponse, ToolCallPart
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.models.test import TestModel
    from pydantic_ai.usage import RunUsage

    from app.evidence.log import Datum
    from app.studio import web

    page = "Abstract. We simulate a crypto market.\n" + "filler text. " * 20_000 + "\nHerding raises volatility by 30 percent.\n"

    async def read_page(url, *, max_chars=12_000):
        return Datum("test", url, {"title": "A paper", "text": page})

    def extractor(messages, info):
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {
            "relevant": True, "gist": "An ABM of a crypto market.",
            "passages": [{"quote": "Herding raises volatility by 30 percent.", "why": "effect size"}]})])

    monkeypatch.setattr(web.scrape, "read_page", read_page)
    monkeypatch.setattr(web, "build_model", lambda key: FunctionModel(extractor))
    chat_id = await turn.new_conversation(store_=studio)
    prepared = await turn.prepare(chat_id, store_=studio, sync=False)
    ctx = RunContext(deps=prepared.state, model=TestModel(), usage=RunUsage())

    out = await web.open_link(ctx, "https://example.org/paper", "How much does herding raise volatility?")
    assert out["passages"][0]["quote"].startswith("Herding raises") and "head" not in out
    assert len(str(out)) < 1_000                                  # the 260K-character page stayed out
    hits = await web.find_in_source(ctx, "volatility by", source=out["source"])
    assert any(line.endswith("Herding raises volatility by 30 percent.") for line in hits["hits"][0]["lines"])
    found = await web.search_sources(ctx, "herding volatility")
    assert any(r["source"] == out["source"] for r in found["results"])
    again = await web.open_link(ctx, "https://example.org/paper")   # read once: the second open comes from the store
    assert again["source"] == out["source"]
    m = web.meter(ctx).as_dict()
    assert m["sources_saved"] == 1 and m["extractor_calls"] == 1 and m["kept_out_of_context_pct"] > 95


async def test_the_research_memory_recalls_and_counts(clean):
    from app.studio import sources as store

    nid = await store.note("ABM herding in crypto", "Stephan et al. (2025) Simple Influx Model reproduces bubbles.", source_ids=[1])
    notes = await store.recall("herding crypto")
    assert notes and notes[0]["note"] == nid
    stats = await store.stats()
    assert stats["notes"] >= 1 and stats["recalls"] >= 1


async def test_a_long_tool_result_is_kept_out_of_the_research_context(studio, clean):
    from pydantic_ai import Agent
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart
    from pydantic_ai.models.function import FunctionModel

    from app.studio.research import KeepLongResultsOut

    seen: list[str] = []

    def model(messages, info):
        returns = [p for m in messages for p in getattr(m, "parts", []) if isinstance(p, ToolReturnPart)]
        if not returns:
            return ModelResponse(parts=[ToolCallPart("big_api", {})])
        seen.append(returns[-1].model_response_str())
        return ModelResponse(parts=[TextPart("done")])

    chat_id = await turn.new_conversation(store_=studio)
    prepared = await turn.prepare(chat_id, store_=studio, sync=False)
    agent = Agent(FunctionModel(model), deps_type=type(prepared.state), capabilities=[KeepLongResultsOut(cap=1_000)])

    @agent.tool_plain
    def big_api() -> str:
        return "row " * 5_000

    await agent.run("go", deps=prepared.state)
    assert '"source"' in seen[0] and len(seen[0]) < 1_200


async def test_treg_toolset_routes_by_symbol_and_provider_and_keeps_long_answers_out(studio, clean, monkeypatch):
    import httpx
    from pydantic_ai import RunContext
    from pydantic_ai.models.test import TestModel
    from pydantic_ai.usage import RunUsage

    from app.evidence.log import Datum
    from app.infra import treg as treg_mod
    from app.studio import treg_tools, web

    seen: list[tuple[str, str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.split("/call/", 1)[1]
        seen.append((endpoint, request.method, dict(request.headers)))
        if endpoint == "treg.stocks.quote.live":
            return httpx.Response(200, json={"output": {"price": 140.5, "open": 139, "high": 141, "low": 138}},
                                  headers={"x-treg-served-by": "finnhub.quote", "x-treg-cost-micro": "0"})
        if endpoint == "bravesearch.web.search":
            return httpx.Response(200, json={"web": {"results": [{"title": "FOMC", "url": "https://fed.gov", "description": "held"}]}},
                                  headers={"x-treg-cost-micro": "5000"})
        if endpoint == "treg.web.search":
            return httpx.Response(200, json={"output": {"results": [{"title": "Exa row", "url": "https://x.org"}]}})
        return httpx.Response(200, json={"rows": ["r" * 50] * 400}, headers={"x-treg-cost-micro": "2000"})

    real = treg_mod.TregService.__init__
    monkeypatch.setattr(treg_mod.TregService, "__init__",
                        lambda self, **kw: real(self, api_key="k", transport=httpx.MockTransport(handler)))

    async def yahoo(symbol, period="2y"):
        return Datum("Yahoo Finance", f"https://finance.yahoo.com/quote/{symbol}/",
                     {"symbol": symbol, "name": "S&P 500", "summary": {}, "series": [{"date": "2026-12-18", "value": 7301.3}]})

    monkeypatch.setattr(treg_tools.macro, "yahoo_history", yahoo)
    chat_id = await turn.new_conversation(store_=studio)
    prepared = await turn.prepare(chat_id, store_=studio, sync=False)
    ctx = RunContext(deps=prepared.state, model=TestModel(), usage=RunUsage())

    assert treg_tools.index_symbol("S&P 500") == "^GSPC" and treg_tools.index_symbol("dow jones") == "^DJI"
    assert treg_tools.index_symbol("NVDA") is None
    assert treg_tools.pair_symbol("BTC-USD") == "BTC/USD" and treg_tools.pair_symbol("ethusdt") == "ETH/USDT"
    assert treg_tools.pair_symbol("AAPL") == "AAPL" and treg_tools.pair_symbol("DX-Y.NYB") == "DX-Y.NYB"
    index = await treg_tools.stock_quote(ctx, "S&P 500")
    assert index["source"] == "Yahoo Finance" and index["latest_close"]["value"] == 7301.3 and not seen
    quote = await treg_tools.stock_quote(ctx, "nvda")
    assert quote["price"] == 140.5 and seen[-1][0] == "treg.stocks.quote.live"

    brave = await web.web_search(ctx, "FOMC", provider="brave")
    assert brave["results"][0]["title"] == "FOMC" and seen[-1][:2] == ("bravesearch.web.search", "GET")
    exa = await web.web_search(ctx, "FOMC", provider="exa")
    assert exa["results"][0]["title"] == "Exa row" and seen[-1][2]["x-treg-route-prefer"] == "exa"

    big = await treg_tools.treg_call(ctx, "some.endpoint", params={"q": "x"}, max_usd=1.0)
    assert big["ok"] and big["source"] and len(str(big)) < 2_000 and big["usd"] == 0.002
    assert seen[-1][2]["x-treg-route-max-cost"].startswith("0.05")           # the cap never goes above $0.05
    assert prepared.state.cost.data_usd["treg"] == pytest.approx(0.007)


async def test_free_form_visuals_keep_data_inline_and_pages_sandboxed(studio, clean):
    from pydantic_ai import RunContext
    from pydantic_ai.models.test import TestModel
    from pydantic_ai.usage import RunUsage

    from app.studio import visuals

    chat_id = await turn.new_conversation(store_=studio)
    prepared = await turn.prepare(chat_id, store_=studio, sync=False)
    ctx = RunContext(deps=prepared.state, model=TestModel(), usage=RunUsage())
    spec = {"mark": "point", "data": {"values": [{"x": 1, "y": 2}]}, "width": 300,
            "encoding": {"x": {"field": "x", "type": "quantitative"}, "y": {"field": "y", "type": "quantitative"}}}
    card = await visuals.vega_chart(ctx, "Funding vs return", spec, ["E3"], "each dot is a day")
    assert card["ok"] and card["card"] == "vega" and "width" not in card["spec"]
    by_url = {"mark": "line", "data": {"url": "https://evil.example/data.json"}}
    assert (await visuals.vega_chart(ctx, "x", by_url, ["E1"]))["ok"] is False
    assert (await visuals.vega_chart(ctx, "x", {"data": {}}, ["E1"]))["ok"] is False
    assert (await visuals.vega_chart(ctx, "x", spec, []))["ok"] is False
    # A date field compared with text drops every row (the empty BTC + 100-day average chart of 19 Dec 2026).
    dated = {**spec, "transform": [{"filter": "datum.d >= '2026-10-04'"}]}
    refused = await visuals.vega_chart(ctx, "x", dated, ["E1"])
    assert refused["ok"] is False and "time(datum.d)" in refused["error"]
    timed = {**spec, "transform": [{"filter": "time(datum.d) >= time('2026-10-04')"}]}
    assert (await visuals.vega_chart(ctx, "x", timed, ["E1"]))["ok"]
    page = await visuals.html_card(ctx, "Run toy", "<svg></svg><script>1</script>", data={"k": [1, 2]}, libs=["d3", "d3"],
                                   height=5_000)
    assert page["ok"] and page["card"] == "html" and page["height"] == 900 and page["libs"] == ["d3"]
    assert (await visuals.html_card(ctx, "x", "<p>", libs=["jquery"]))["ok"] is False


def test_the_after_budget_chain_has_no_free_models_and_backs_up_claude():
    from app.infra.llm import models

    chain = models.model_table()["chains"]["after-budget"]
    assert chain == ["deepseek:deepseek-flash", "respan:respan/deepseek-v4.1-flash-1214",
                     "openrouter-paid:deepseek/deepseek-v4.1-flash-1214", "respan:meta/muse-ember-1.1",
                     "openrouter-paid:meta/muse-ember-1.1", "respan:inkling-2-mini",
                     "openrouter-paid:thinkingmachines/inkling-2-mini"]
    assert not any(k.startswith("openrouter-free:") or k.endswith(":free") for k in chain)
    assert models.model_table()["fallback"] == "chain:after-budget"


def test_step_lines_are_plain_english():
    from app.studio.activity import agent_step, step

    assert step("ask_desks", {"briefs": [{"desk": "derivatives"}, {"desk": "flows"}]}) == "Asking the derivatives and flows desks"
    assert step("web_search", {"query": "FOMC", "provider": "exa"}) == "Searching the web with Exa: FOMC"
    assert step("open_link", {"url": "https://www.federalreserve.gov/a"}) == "Reading federalreserve.gov"
    assert step("vega_chart", {"title": "Funding vs return"}) == "Drawing a chart: Funding vs return"
    assert step("no_such_tool", None) == "No such tool"          # never raises
    assert agent_step("desk_derivatives") == "The derivatives desk is gathering data"


def test_old_tool_results_are_trimmed_but_newest_turn_is_whole():
    from pydantic_ai.messages import ModelRequest, ToolReturnPart

    from app.studio.recall import trim

    long = "x " * 2000
    old = [ModelRequest(parts=[ToolReturnPart(tool_name="ask_desks", content=long, tool_call_id="c1")])]
    new = [ModelRequest(parts=[ToolReturnPart(tool_name="ask_desks", content=long, tool_call_id="c2")])]
    out = trim([old, new])
    assert 'tool_result("c1")' in out[0].parts[0].content and len(out[0].parts[0].content) < 900
    assert out[1].parts[0].content == long


def test_kzai_snapshot_reads_the_latest_day():
    from app.studio.tools import kzai_snapshot

    day = {"run": {"verdict": "neutral", "buy_usd": 750.7, "sell_usd": 559.2, "net_flow_usd": 191.5, "crowd_equity_usd": 1e6,
                   "simulation_date": "2026-12-18", "payload": {"market": {"date": "2026-12-18", "close": 45698, "rsi": 29.5},
                                                                 "belief": {"heads_bearish": 6}, "sentiment": {"overall": -0.5}}}}
    text = kzai_snapshot([day])
    assert "2026-12-18" in text and "Verdict neutral" in text and "6 bearish" in text
    assert kzai_snapshot([]) is None


def test_no_nul_strips_at_any_depth():
    from app.shared.text import no_nul

    assert no_nul({"a": ["x\x00y", {"b": "\x00"}], "c": 1}) == {"a": ["xy", {"b": ""}], "c": 1}


def test_arxiv_abstract_links_open_the_full_paper():
    from app.studio.web import full_text_url

    assert full_text_url("https://arxiv.org/abs/2304.03442") == "https://arxiv.org/pdf/2304.03442"
    assert full_text_url("https://example.com/a") == "https://example.com/a"


async def test_owner_renames_a_chat(studio, clean):
    async with client() as c:
        chat_id = (await c.post("/api/conversations", json={})).json()["id"]
        r = await c.patch(f"/api/conversations/{chat_id}", json={"title": "  BTC   vs crowd \n flow "})
        assert r.status_code == 200 and r.json()["title"] == "BTC vs crowd flow"
        assert (await c.patch(f"/api/conversations/{chat_id}", json={"title": "   "})).status_code == 422
        assert (await c.patch("/api/conversations/999999", json={"title": "x"})).status_code == 404
        rows = (await c.get("/api/conversations")).json()
    assert next(r for r in rows if r["id"] == chat_id)["title"] == "BTC vs crowd flow"


def test_first_title_is_short():
    from app.studio.app import short_title
    long = "Bitcoin'in 100 günlük ortalaması ile KZAI kalabalık net akışını aynı grafikte çiz, son 6 ay olsun.\n\nİkinci paragraf."
    t = short_title(long)
    assert t.endswith("…") and len(t) <= 61 and "\n" not in t
    assert short_title("## BTC?") == "BTC?" and short_title("  \n\n") is None


async def test_auto_memory_keeps_updates_and_forgets_after_a_turn(studio, clean, monkeypatch):
    from app.conversation import store
    from app.studio import autosave
    from app.studio import memory as memory_store

    chat_id = await turn.new_conversation("game theory chat", store_=studio)
    stale = await memory_store.remember("Wants the 100-day average vs KZAI flows chart, which failed once", "open")
    rough = await memory_store.remember("Likes charts", "preference")
    messages = [ModelRequest(parts=[UserPromptPart("Oyun teorisi açısından son haftaya bak, 100 günlük ortalama grafiğini de çiz")]),
                ModelResponse(parts=[ToolCallPart("vega_chart", {"title": "MA100 vs flows"})]),
                ModelResponse(parts=[TextPart("Here is the week as a coordination game, and the chart.")])]
    seq = await store.append(chat_id, messages, cost={"total_usd": 0.10})
    seen: list[str] = []

    def extractor(msgs, info: AgentInfo) -> ModelResponse:
        seen.append(_prompts(msgs)[0])
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"changes": [
            {"action": "add", "kind": "profile", "text": "Reads the market through game theory", "tags": ["game-theory"]},
            {"action": "update", "id": rough["id"], "kind": "preference", "text": "Wants scaled comparison charts"},
            {"action": "forget", "id": stale["id"]},
            {"action": "add", "kind": "fact", "text": "a fourth change is dropped"},
        ]})])

    monkeypatch.setattr(autosave, "build_model", lambda key: FunctionModel(extractor))
    out = await autosave.run(chat_id, seq, messages, member_id=None)

    assert "PERSON: Oyun teorisi" in seen[0] and "(tool vega_chart)" in seen[0] and f"M{stale['id']} (open)" in seen[0]
    assert [c["action"] for c in out["changes"]] == ["add", "update", "forget"]
    kept = {m["text"]: m for m in await memory_store.items()}
    assert set(kept) == {"Reads the market through game theory", "Wants scaled comparison charts"}
    auto = kept["Reads the market through game theory"]
    assert auto["kind"] == "profile" and auto["auto"] and auto["chat_title"] == "game theory chat"
    from sqlalchemy import select
    async with session() as db:
        row = (await db.execute(select(ConversationMessage).where(ConversationMessage.conversation_id == chat_id))).scalars().one()
    assert row.cost["memory"]["usd"] == out["cost_usd"] and row.cost["total_usd"] >= 0.10


def test_auto_memory_is_off_unless_settings_say_so():
    from app.studio import autosave

    assert autosave.schedule(1, 1, [], member_id=None) is None     # conftest turns it off for every test


def test_a_claude_call_that_fell_back_is_priced_at_the_model_that_answered():
    from pydantic_ai.usage import RequestUsage, RunUsage

    from app.infra.llm.models import RunCost

    answered = ModelResponse(parts=[TextPart("ok")], model_name="deepseek-flash",
                             usage=RequestUsage(input_tokens=1_000_000, output_tokens=0))
    claude = ModelResponse(parts=[TextPart("ok")], model_name="claude-sonnet-5-5",
                           usage=RequestUsage(input_tokens=1_000_000, output_tokens=0))
    usage = RunUsage(requests=1, input_tokens=1_000_000)
    cost = RunCost()
    fell = cost.add_run("kirke", "anthropic:claude-sonnet-5-5", usage, [answered])
    normal = cost.add_run("kirke", "anthropic:claude-sonnet-5-5", usage, [claude])
    assert normal == 2.0 and 0 < fell < normal and cost.runs[0]["answered_by"] == ["deepseek-flash"]
