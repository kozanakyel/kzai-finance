"""Jev, TypeSafe's decision model, through OpenRouter and PydanticAI: typed questions in, probabilities out.

OpenRouter serves Jev's System One API (``https://openrouter.ai/api/v1/systemone``) with the
same OpenRouter key; PydanticAI's ``SystemOneModel`` speaks it. Each field of ``output_type`` is
one question (a ``Literal`` is a pick-one); Jev answers each with a distribution, reported in
``ModelResponse.provider_details["probabilities"]``. The caller draws from those distributions
itself, so a replayed day decides the same way. The version is pinned so a day replays on the
model it ran on.
"""
from __future__ import annotations

import os
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai import Agent  # noqa: E402
from pydantic_ai.models.system_one import SystemOneModel  # noqa: E402
from pydantic_ai.providers.system_one import SystemOneProvider  # noqa: E402

from app.config.settings import settings  # noqa: E402
from app.infra.services.tracing import report_generation, traceable  # noqa: E402

JEV_MODEL = "typesafe/jev-1.14"
OPENROUTER_SYSTEM_ONE = "https://openrouter.ai/api/v1"
JEV_INPUT_USD_PER_M = 0.042          # OpenRouter's listed input price; output tokens are free
_MODEL: Any = None


def jev_model() -> Any:
    global _MODEL
    if _MODEL is None:
        _MODEL = SystemOneModel(JEV_MODEL, provider=SystemOneProvider(base_url=OPENROUTER_SYSTEM_ONE,
                                                                      api_key=settings.open_router_api_key or None))
    return _MODEL


@traceable(run_type="llm", name="jev", process_inputs=lambda i: {"state": i.get("state")})
async def decide(output_type: type, instructions: str, state: str, model: Any = None) -> tuple[Any, dict, float]:
    """``(answer, probabilities per question, cost in USD)`` for one state."""
    agent = Agent(model or jev_model(), output_type=output_type, instructions=instructions)
    result = await agent.run(state)
    details = result.response.provider_details or {}
    usage = result.usage
    cost = float(getattr(usage, "cost", None) or 0.0) or (int(usage.input_tokens or 0) * JEV_INPUT_USD_PER_M / 1_000_000)
    probabilities = dict(details.get("probabilities") or {})
    report_generation(JEV_MODEL, {"input": int(usage.input_tokens or 0), "output": int(usage.output_tokens or 0)}, cost,
                      {"probabilities": probabilities})
    return result.output, probabilities, cost


__all__ = ["JEV_MODEL", "decide", "jev_model"]
