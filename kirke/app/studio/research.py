"""The research sub-agent's harness, added at run time (agents/research/agent.yaml holds the rest).

The agent searches and reads through Kirke's light web tools (app/studio/web.py): a page's full text goes to
research_sources and the agent sees only quoted passages, a head, or grep hits. Treg's MCP tools reach the rest
of the catalogue. Four rules keep the context small, the way Claude Code keeps files out of its context:

    KeepLongResultsOut   a tool result over 4,000 characters is stored as a source; the agent gets an id and a head
    shorten_old_results  every tool result but the newest two is cut to 1,500 characters
    FinishNow            past 200K input tokens the agent may only answer
    the extractor        a cheap model reads pages for it (open_link with a question)

The first live test (19 Dec 2026) is why: Claude's server-side web search kept every page it found in the
context and re-read it on each request; one request counted 295K input tokens.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.capabilities import MCP, AbstractCapability, ProcessHistory
from pydantic_ai.messages import ModelMessage, ModelRequest, ToolReturnPart

from app.config.settings import settings

TREG_TOOLS = ["catalog_search", "catalog_get", "call", "call_result", "task_status", "balance"]


KEEP_FULL = 2
SHORT_CHARS = 1_500


def shorten_old_results(messages: list[ModelMessage]) -> list[ModelMessage]:
    """Cut the text of every tool result but the newest ``KEEP_FULL`` to ``SHORT_CHARS`` characters."""
    returns = [part for m in messages if isinstance(m, ModelRequest) for part in m.parts if isinstance(part, ToolReturnPart)]
    for part in returns[:-KEEP_FULL] if len(returns) > KEEP_FULL else []:
        text = part.model_response_str()
        if len(text) > SHORT_CHARS:
            part.content = text[:SHORT_CHARS] + f" ... [cut from {len(text):,} characters; the full text was read earlier]"
    return messages


FINISH_AT = 200_000


@dataclass
class FinishNow(AbstractCapability[Any]):
    """Past ``at`` input tokens in a run, the next request offers only the answer (no search, fetch or Treg)."""

    at: int = FINISH_AT

    async def before_model_request(self, ctx: RunContext[Any], request_context: Any) -> Any:
        if ctx.usage.input_tokens < self.at:
            return request_context
        params = replace(request_context.model_request_parameters, function_tools=[], native_tools=[])
        return replace(request_context, model_request_parameters=params)


RESULT_CAP = 4_000


@dataclass
class KeepLongResultsOut(AbstractCapability[Any]):
    """A tool result longer than ``cap`` characters (a Treg API answer, a long list) goes into the source store;
    the agent gets its source id and the first 800 characters, and greps the rest."""

    cap: int = RESULT_CAP

    async def wrap_tool_execute(self, ctx: RunContext[Any], *, call: Any, tool_def: Any, args: Any, handler: Any) -> Any:
        result = await handler(args)
        text = result if isinstance(result, str) else json.dumps(result, default=str, ensure_ascii=False)
        if len(text) <= self.cap or tool_def.name in KEEP_WHOLE:
            return result
        from app.studio import sources as store
        from app.studio.web import meter

        if not isinstance(result, str):    # one record per line, so a grep returns a date with its value
            text = store.records_text(result)
        saved = await store.save(text, title=f"{tool_def.name} {json.dumps(args, default=str)[:200]}", kind="api",
                                 conversation_id=getattr(ctx.deps, "conversation_id", None))
        m = meter(ctx)
        m.capped_results += 1
        m.sources_saved += 1
        m.chars_saved += len(text)
        return {"source": saved["id"], "chars": len(text), "head": text[:800],
                "more": "the full result is in the source store: use find_in_source with this source id"}


KEEP_WHOLE = {"write_file", "plot", "final_result"}


def research_capabilities() -> list[Any]:
    """Treg's whole catalogue, long results kept out of the context, old results cut, and an answer-now switch.
    Web search and page reading are Kirke's own light tools (app/studio/web.py), not Claude's server-side search:
    that search put every page it found into the context and re-read it on each request."""
    caps: list[Any] = [KeepLongResultsOut(), ProcessHistory(shorten_old_results), FinishNow()]
    if settings.treg_api_key:
        caps.append(MCP(f"{settings.treg_base_url.rstrip('/')}/mcp/", authorization_token=settings.treg_api_key,
                        allowed_tools=TREG_TOOLS, tool_prefix="treg", id="treg"))
    return caps
