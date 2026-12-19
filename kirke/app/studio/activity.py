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

from app.infra.llm.pricing import MODEL_PRICES_PER_M, estimate_cost_usd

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


def price_key(model_name: str | None, provider: str | None = None) -> str | None:
    """The pricing table's key for a response's model (``claude-sonnet-5-5`` -> ``anthropic:claude-sonnet-5-5``)."""
    if not model_name:
        return None
    if provider and f"{provider}:{model_name}" in MODEL_PRICES_PER_M:
        return f"{provider}:{model_name}"
    return next((k for k in MODEL_PRICES_PER_M if k.split(":", 1)[1] == model_name), None)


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


@dataclass
class Activity(AbstractCapability[Any]):
    """Reports runs, model requests, tools and skills to the turn's feed. No feed, no work."""

    async def before_run(self, ctx: RunContext[Any]) -> None:
        feed = current_feed.get()
        if feed is not None:
            feed.stats(_agent(ctx)).runs += 1
            feed.emit("agent-start", _agent(ctx), text=_brief(ctx.prompt) if isinstance(ctx.prompt, str) else None)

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
        feed.emit("model-start", agent, model=getattr(ctx.model, "model_name", None))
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
        return response

    async def wrap_tool_execute(self, ctx: RunContext[Any], *, call: Any, tool_def: Any, args: Any, handler: Any) -> Any:
        feed = current_feed.get()
        if feed is None:
            return await handler(args)
        agent = _agent(ctx)
        skill = call.tool_name == SKILL_TOOL
        kind = "skill" if skill else "tool"
        feed.emit(f"{kind}-start", agent, tool=call.tool_name, id=call.tool_call_id, text=_brief(args))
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
