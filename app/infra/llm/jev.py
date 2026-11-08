"""Jev, TypeSafe's decision model, through PydanticAI: typed questions in, probabilities out.

Each field of ``output_type`` is one question (a ``Literal`` is a pick-one); Jev answers each with
a distribution, reported in ``ModelResponse.provider_details["probabilities"]``. The caller draws
from those distributions itself, so a replayed day decides the same way.
"""
from __future__ import annotations

import os
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai import Agent  # noqa: E402
from pydantic_ai.models.typesafe import TypeSafeModel  # noqa: E402
from pydantic_ai.providers.typesafe import TypeSafeProvider  # noqa: E402

from app.config.settings import settings  # noqa: E402

JEV_MODEL = "jev-latest"
_MODEL: Any = None


def jev_model() -> Any:
    global _MODEL
    if _MODEL is None:
        _MODEL = TypeSafeModel(JEV_MODEL, provider=TypeSafeProvider(api_key=settings.typesafe_api_key or None))
    return _MODEL


async def decide(output_type: type, instructions: str, state: str, model: Any = None) -> tuple[Any, dict, float]:
    """``(answer, probabilities per question, cost in USD)`` for one state."""
    agent = Agent(model or jev_model(), output_type=output_type, instructions=instructions)
    result = await agent.run(state)
    details = result.response.provider_details or {}
    cost = float(getattr(result.usage, "cost", None) or 0.0)
    return result.output, dict(details.get("probabilities") or {}), cost


__all__ = ["JEV_MODEL", "decide", "jev_model"]
