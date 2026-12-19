"""What the agents are doing right now, for the owner who waits in Studio.

``Activity`` is a capability every agent carries (``app.agents.registry`` adds it). It reports each agent
run, model request, tool call and skill load to the turn's ``Feed`` when there is one, and does nothing
otherwise, so the weekly pipeline and the command-line chat are unchanged. The feed goes to the browser as
``data-activity`` events in the same stream as the answer, and its totals per agent end up on the turn.
"""
from __future__ import annotations

import asyncio
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.capabilities import AbstractCapability

from app.infra.llm.pricing import estimate_cost_usd, price_key

SKILL_TOOL = "load_capability"


@dataclass
class AgentStats:
    agent: str
    model: str | None = None
    requests: int = 0
    tools: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0
    runs: int = 0


@dataclass
class Feed:
    """One turn's activity: a queue the stream reads and totals per agent."""

    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    started: float = field(default_factory=time.monotonic)
    agents: dict[str, AgentStats] = field(default_factory=dict)
    seq: int = 0

    def emit(self, kind: str, agent: str, **data: Any) -> None:
        self.seq += 1
        self.queue.put_nowait({"n": self.seq, "kind": kind, "agent": agent,
                               "t": round(time.monotonic() - self.started, 2), **data})

    def stats(self, agent: str) -> AgentStats:
        return self.agents.setdefault(agent, AgentStats(agent))

    def summary(self) -> dict[str, Any]:
        rows = [vars(s) | {"cost_usd": round(s.cost_usd, 6), "seconds": round(s.seconds, 1)} for s in self.agents.values()]
        return {"agents": rows, "seconds": round(time.monotonic() - self.started, 1),
                "tokens_in": sum(s.tokens_in for s in self.agents.values()),
                "tokens_out": sum(s.tokens_out for s in self.agents.values()),
                "cost_usd": round(sum(s.cost_usd for s in self.agents.values()), 6),
                "requests": sum(s.requests for s in self.agents.values()),
                "tools": sum(s.tools for s in self.agents.values())}


current_feed: ContextVar[Feed | None] = ContextVar("studio_feed", default=None)


def _agent(ctx: RunContext[Any]) -> str:
    return getattr(ctx.agent, "name", None) or "agent"


def _brief(args: Any, limit: int = 140) -> str:
    """A one-line view of a tool's arguments."""
    if hasattr(args, "model_dump"):
        args = args.model_dump()
    if isinstance(args, dict):
        for key in ("query", "question", "brief", "url", "title", "name", "symbol", "text", "briefs"):
            if key in args and args[key]:
                value = args[key]
                if key == "briefs" and isinstance(value, list):
                    value = ", ".join(str(b.get("desk") if isinstance(b, dict) else getattr(b, "desk", b)) for b in value)
                return str(value)[:limit]
        return ", ".join(f"{k}={str(v)[:30]}" for k, v in list(args.items())[:3])[:limit]
    return str(args)[:limit]


def _arg(args: Any, *keys: str) -> Any:
    if hasattr(args, "model_dump"):
        args = args.model_dump()
    if not isinstance(args, dict):
        return None
    return next((args[k] for k in keys if args.get(k)), None)


def _desks(args: Any) -> str:
    briefs = _arg(args, "briefs") or []
    names = [str(b.get("desk") if isinstance(b, dict) else getattr(b, "desk", "")).replace("_", " ") for b in briefs]
    names = [n for n in names if n]
    return " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + " and " + names[-1]


def _host(url: Any) -> str:
    from urllib.parse import urlparse

    return urlparse(str(url or "")).netloc.removeprefix("www.") or "a page"


def _q(value: Any, limit: int = 70) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


# One short English line per step, filled from the tool's own arguments. Another language = another table.
STEPS: dict[str, Any] = {
    "ask_desks": lambda a: f"Asking the {_desks(a) or 'research'} desk{'s' if ' and ' in _desks(a) else ''}",
    "ask_kzai": lambda a: f"Asking KZAI's crowd: {_q(_arg(a, 'brief'))}",
    "research": lambda a: f"Handing a literature task to the research agent: {_q(_arg(a, 'task', 'brief'))}",
    "web_search": lambda a: f"Searching the {({'news': 'news', 'papers': 'papers'}).get(_arg(a, 'kind') or '', 'web')}"
                            f"{' with ' + str(_arg(a, 'provider')).title() if _arg(a, 'provider') not in (None, 'auto') else ''}"
                            f": {_q(_arg(a, 'query'))}",
    "web_answer": lambda a: f"Looking up: {_q(_arg(a, 'question'))}",
    "open_link": lambda a: f"Reading {_host(_arg(a, 'url'))}",
    "find_in_source": lambda a: f"Finding \"{_q(_arg(a, 'pattern'), 40)}\" in what was read",
    "search_sources": lambda a: f"Searching earlier reading: {_q(_arg(a, 'query'))}",
    "recall_notes": lambda a: f"Checking research notes: {_q(_arg(a, 'query'))}",
    "save_note": lambda a: "Saving a research note",
    "stock_quote": lambda a: f"Getting the latest {_arg(a, 'symbol')} price",
    "stock_history": lambda a: f"Getting {_arg(a, 'symbol')} price history",
    "treg_find": lambda a: f"Looking for a data source: {_q(_arg(a, 'job'))}",
    "treg_call": lambda a: f"Calling {_arg(a, 'endpoint_id')}",
    "price_now": lambda a: f"Getting the {_arg(a, 'symbol') or 'BTC'} price",
    "candles": lambda a: f"Getting {_arg(a, 'symbol') or 'BTC'} candles",
    "indicators": lambda a: f"Computing {_arg(a, 'symbol') or 'BTC'} indicators",
    "plot": lambda a: f"Drawing a chart: {_q(_arg(a, 'title'))}",
    "vega_chart": lambda a: f"Drawing a chart: {_q(_arg(a, 'title'))}",
    "html_card": lambda a: f"Building an interactive page: {_q(_arg(a, 'title'))}",
    "draw_chart": lambda a: f"Drawing {str(_arg(a, 'kind') or 'a chart').replace('_', ' ')}",
    "stats": lambda a: "Setting out the key figures",
    "table": lambda a: f"Making a table: {_q(_arg(a, 'title'))}",
    "remember": lambda a: "Saving to memory",
    "forget": lambda a: "Removing a memory",
    "memory_search": lambda a: f"Searching memory: {_q(_arg(a, 'query'))}",
    "write_file": lambda a: f"Writing {_arg(a, 'name') or 'a file'}",
    "draft_report": lambda a: "Drafting a report",
    "load_capability": lambda a: f"Loading the {str(_arg(a, 'id') or '').replace('-', ' ')} playbook",
}
AGENT_STEPS = {"kirke": "Reading your question", "kzai": "KZAI agent at work", "research": "Research agent at work",
               "summarizer": "Summarising the conversation so far", "extractor": "Picking the passages that answer"}


def step(tool: str, args: Any) -> str:
    """The step's line for the owner: the template, or the tool's name and its main argument."""
    try:
        if tool in STEPS:
            return STEPS[tool](args)
    except Exception:  # noqa: BLE001 - a line never breaks a turn
        pass
    if tool.startswith("treg_"):          # the research agent's Treg MCP tools
        return f"Treg: {tool.removeprefix('treg_').replace('_', ' ')}"
    brief = _brief(args, 70) if args else ""
    return f"{tool.replace('_', ' ').capitalize()}{': ' + brief if brief else ''}"


def agent_step(agent: str) -> str:
    if agent.startswith("desk_"):
        return f"The {agent.removeprefix('desk_').replace('_', ' ')} desk is gathering data"
    return AGENT_STEPS.get(agent, f"{agent} at work")


def narration(response: Any) -> str | None:
    """What the model said between its tool calls ("First the liquidations..."), shortened to one line."""
    parts = getattr(response, "parts", []) or []
    if not any(type(p).__name__ == "ToolCallPart" for p in parts):
        return None
    text = " ".join(getattr(p, "content", "") for p in parts if type(p).__name__ == "TextPart").strip()
    return _q(text, 160) if text else None


@dataclass
class Activity(AbstractCapability[Any]):
    """Reports runs, model requests, tools and skills to the turn's feed. No feed, no work."""

    async def before_run(self, ctx: RunContext[Any]) -> None:
        feed = current_feed.get()
        if feed is not None:
            feed.stats(_agent(ctx)).runs += 1
            feed.emit("agent-start", _agent(ctx), text=_brief(ctx.prompt) if isinstance(ctx.prompt, str) else None,
                      say=agent_step(_agent(ctx)))

    async def after_run(self, ctx: RunContext[Any], *, result: Any) -> Any:
        feed = current_feed.get()
        if feed is not None:
            s = feed.stats(_agent(ctx))
            feed.emit("agent-done", _agent(ctx), tokens_in=s.tokens_in, tokens_out=s.tokens_out,
                      cost_usd=round(s.cost_usd, 6), requests=s.requests, tools=s.tools)
        return result

    async def on_run_error(self, ctx: RunContext[Any], *, error: BaseException) -> Any:
        feed = current_feed.get()
        if feed is not None:
            feed.emit("agent-error", _agent(ctx), text=f"{type(error).__name__}: {error}"[:200])
        raise error

    async def wrap_model_request(self, ctx: RunContext[Any], *, request_context: Any, handler: Any) -> Any:
        feed = current_feed.get()
        if feed is None:
            return await handler(request_context)
        agent = _agent(ctx)
        name = getattr(ctx.model, "model_name", None) or ""
        feed.emit("model-start", agent, model=name.split(",")[0].removeprefix("fallback:") or None)
        t0 = time.monotonic()
        response = await handler(request_context)
        seconds = time.monotonic() - t0
        usage = response.usage
        key = price_key(response.model_name, response.provider_name)
        cost = estimate_cost_usd(key, usage.input_tokens, usage.output_tokens, usage.cache_read_tokens,
                                 usage.cache_write_tokens) if key else 0.0
        s = feed.stats(agent)
        s.model, s.requests = key or response.model_name, s.requests + 1
        s.tokens_in += usage.input_tokens
        s.tokens_out += usage.output_tokens
        s.cost_usd += cost
        s.seconds += seconds
        feed.emit("model-done", agent, model=key or response.model_name, tokens_in=usage.input_tokens,
                  tokens_out=usage.output_tokens, cost_usd=cost, seconds=round(seconds, 2))
        said = narration(response)
        if said:
            feed.emit("note", agent, say=said)
        return response

    async def wrap_tool_execute(self, ctx: RunContext[Any], *, call: Any, tool_def: Any, args: Any, handler: Any) -> Any:
        feed = current_feed.get()
        if feed is None:
            return await handler(args)
        agent = _agent(ctx)
        skill = call.tool_name == SKILL_TOOL
        kind = "skill" if skill else "tool"
        feed.emit(f"{kind}-start", agent, tool=call.tool_name, id=call.tool_call_id, text=_brief(args),
                  say=step(call.tool_name, args))
        feed.stats(agent).tools += 1
        t0 = time.monotonic()
        try:
            result = await handler(args)
        except Exception as exc:
            feed.emit(f"{kind}-error", agent, tool=call.tool_name, id=call.tool_call_id, text=f"{type(exc).__name__}"[:120],
                      seconds=round(time.monotonic() - t0, 2))
            raise
        ok = not (isinstance(result, dict) and result.get("ok") is False)
        feed.emit(f"{kind}-done", agent, tool=call.tool_name, id=call.tool_call_id, ok=ok,
                  seconds=round(time.monotonic() - t0, 2))
        return result
