"""What every agent tool has in common.

A tool is a thin wrapper: it calls a source (``app/sources``), files what came back as evidence and
hands the agent the data with its id. A tool never raises into the agent loop: a failure comes back
as ``{"ok": false, ...}``, so a missing key or a dead API is something the agent reports, not
something that stops the run. Long series are cut for the agent; the evidence keeps them whole.

PydanticAI traces each tool call (arguments and result) in Langfuse; the source underneath opens
its own observation (``source:<kind>``) saying whether it was fetched or read from the cache.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from pydantic_ai import RunContext

from app.evidence.log import Datum
from app.runtime.state import RunState
from app.shared.clock import utcnow

Ctx = RunContext[RunState]


def failure(source: str, error: str) -> dict[str, Any]:
    return {"ok": False, "source": source, "retrieved_at": utcnow().strftime("%Y-%m-%d %H:%M UTC"), "error": error}


async def filed(ctx: Ctx, source: str, fetch: Callable[[], Awaitable[Datum]]) -> dict[str, Any]:
    """Run one source call, file it as evidence, and shape the answer for the agent."""
    try:
        datum = await fetch()
        row = await ctx.deps.log.add(datum)
    except Exception as exc:  # noqa: BLE001 - the agent explains a failure, it does not crash on it
        return failure(source, f"{type(exc).__name__}: {exc}")
    return row.for_agent()


async def file_computed(ctx: Ctx, datum: Datum) -> dict[str, Any]:
    """File a value Kirke computed itself (arithmetic over data already fetched)."""
    try:
        row = await ctx.deps.log.add(datum)
    except Exception as exc:  # noqa: BLE001
        return failure(datum.source, f"{type(exc).__name__}: {exc}")
    return row.for_agent()
