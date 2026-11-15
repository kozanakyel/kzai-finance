"""The guard at the door: Jev reads a question left on the site and returns typed picks with a
probability for each. It decides nothing by itself: the reading is stored with the question
and shown to the owner, who decides what happens to it.

Jev is TypeSafe's decision model, served through OpenRouter (the same model KZAI's wake-ups
use). Each field of ``Door`` is one pick-one question; the answer carries a distribution per
field, so a pick the model was unsure of can be marked as such.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Literal

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic import BaseModel, Field  # noqa: E402
from pydantic_ai import Agent  # noqa: E402
from pydantic_ai.models.system_one import SystemOneModel  # noqa: E402
from pydantic_ai.providers.system_one import SystemOneProvider  # noqa: E402

from desk.agents.prompts import prompt  # noqa: E402
from desk.config.settings import settings  # noqa: E402
from desk.infra.tracing import trace  # noqa: E402
from desk.shared.errors import MissingKeyError  # noqa: E402

OPENROUTER = "https://openrouter.ai/api/v1"
SURE = 0.7      # a pick below this probability is shown to the owner as unsure


class Door(BaseModel):
    in_scope: Literal["yes", "no"] = Field(description=(
        "yes when the question is about Bitcoin, the Bitcoin market, something that moves it, or KZAI's simulated crowd of "
        "Bitcoin investors; no for another coin or asset on its own, or anything unrelated or abusive"))
    kind: Literal["state", "event", "news", "mirror", "record", "none"] = Field(description=(
        "state: how the crowd stands now; event: a specific move or day; news: a news item and what the crowd made of it; "
        "mirror: the asker considers doing something or asks what to do; record: how often the crowd is right; none: out of scope"))
    asks_for_advice: Literal["yes", "no"] = Field(description="yes when the asker asks what they should do with their own money")
    asks_for_forecast: Literal["yes", "no"] = Field(description="yes when the asker asks for a future price")
    answer_size: Literal["short_mail", "full_report"] = Field(description=(
        "short_mail when two or three sentences from the record answer it; full_report when it needs charts, history and context"))


@lru_cache
def guard_agent() -> Agent[None, Door]:
    if not settings.open_router_api_key:
        raise MissingKeyError("OPEN_ROUTER_API_KEY")
    model = SystemOneModel(settings.guard_model, provider=SystemOneProvider(base_url=OPENROUTER, api_key=settings.open_router_api_key))
    return Agent(model, output_type=Door, instructions=prompt("guard"), name="guard")


async def read_question(question: str) -> dict[str, Any]:
    """The guard's reading: the picks, how sure each one is, and which are unsure.
    Never raises: a guard that could not answer is recorded as such, and the question is kept."""
    async with trace("guard", run_type="agent", inputs={"question": question}) as span:
        try:
            result = await guard_agent().run(f"The question:\n\"{question}\"")
        except Exception as exc:  # noqa: BLE001 - the question matters more than its label
            reading = {"ok": False, "model": settings.guard_model, "error": f"{type(exc).__name__}: {exc}"[:300]}
            span.set(outputs=reading)
            return reading
        details = result.response.provider_details or {}
        distributions = details.get("probabilities") if isinstance(details, dict) else None
        picks = result.output.model_dump()
        sure = {name: round(float(max(dist.values())), 3) for name, dist in (distributions or {}).items()
                if isinstance(dist, dict) and dist and name in picks}
        reading = {"ok": True, "model": settings.guard_model, **picks, "probability": sure,
                   "unsure": sorted(name for name, p in sure.items() if p < SURE)}
        span.set(outputs=reading)
        return reading
