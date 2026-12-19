"""The research desks: Haiku agents that read raw data with their own tools and hand back typed findings.

Each desk is a folder under ``agents/desks/`` (``agent.yaml`` and ``instructions.md``); its tools
are ``app/tools/<desk>.py`` plus the shared market tools. Today there are seven:

    crowd          KZAI's simulated crowd: the record, the days, the arithmetic
    bitcoin_chain  cost basis, exchange flows, activity, mining
    ethereum       stablecoins on Ethereum, WBTC, gas, ETH/BTC
    flows          spot ETFs, IBIT, the Coinbase premium, total stablecoins
    derivatives    funding, open interest, long/short, options, liquidations
    macro          rates, the dollar, stocks, gold, the calendar
    news           headlines, dated articles, X, Reddit, search interest, Fear and Greed

A desk sees only its brief (app/agents/briefs/desk.py), never the reader's question; it returns a
DeskReport whose every finding cites evidence ids its own tools filed in this run
(app/agents/guards/desk.py). Desk runs are traced in Langfuse under the run that asked for them.
"""
from __future__ import annotations

from typing import Any

from pydantic_ai import Agent
from pydantic_ai.exceptions import UsageLimitExceeded

from app.agents.briefs.desk import brief_text
from app.agents.desks.types import DeskBrief, DeskReport
from app.agents.registry import build_agent, model_key, usage_limits
from app.agents.spec import desk_agent_name
from app.infra.llm.models import build_model, run_totals
from app.infra.tracing import trace
from app.runtime.state import RunState


def desk_agent(desk: str) -> Agent[RunState, DeskReport]:
    return build_agent(desk_agent_name(desk))


async def run_desk(state: RunState, brief: DeskBrief) -> DeskReport | dict[str, Any]:
    """One desk on one brief. A desk that fails comes back as ``{"ok": False, ...}``; the run goes on."""
    name = desk_agent_name(brief.desk)
    limits = usage_limits(name, tool_calls=brief.max_tool_calls + 3)
    async with trace(f"desk:{brief.desk}", run_type="agent", inputs={"brief": brief.model_dump(mode="json")}) as span:
        try:
            override = (getattr(state, "studio", None) or {}).get("desk_model")   # Studio past its budget: the chain
            result = await desk_agent(brief.desk).run(brief_text(state, brief), deps=state, usage_limits=limits,
                                                      **({"model": build_model(override)} if override else {}))
        except UsageLimitExceeded as exc:
            span.set(outputs={"ok": False, "error": str(exc)})
            return {"ok": False, "desk": brief.desk, "error": f"the desk ran past its limits: {exc}"}
        except Exception as exc:  # noqa: BLE001 - the lead goes on without this desk
            span.set(outputs={"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return {"ok": False, "desk": brief.desk, "error": f"{type(exc).__name__}: {exc}"}
        key = override or model_key(name)
        usd = state.cost.add_run(f"desk:{brief.desk}", key, result.usage, result.new_messages())
        span.add_metadata(run_totals(key, result.usage, usd))
        span.set(outputs=result.output.model_dump(mode="json"))
        return result.output
