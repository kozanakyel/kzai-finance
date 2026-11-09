"""The month the society remembers, written on its last day from the month's events."""
from __future__ import annotations

import json
from datetime import date

from app.config.ai_settings import AI_SETTINGS
from app.infra.llm.persona_agent import persona_model, run_agent
from app.infra.services.tracing import traceable
from app.shared.logger import get_logger
from app.society.models import SocietyMemory

logger = get_logger("app.crowd.society_month")

MONTH_PROMPT = """You keep the memory of a small crowd of people who trade one coin. Read the days of
this month the crowd talked about and write, in two to five plain sentences, what this month was
for the crowd: what kept happening, who stood out, how it felt to be in it. Use only the names and
numbers in the input. Return ONLY a JSON object: {"month": "<text>"}."""


@traceable(run_type="chain", name="society_month", process_inputs=lambda i: {"first": str(i.get("first")), "last": str(i.get("last")),
                                                                          "events": len(i.get("events") or [])})
async def society_month(events: list[SocietyMemory], first: date, last: date, model=None) -> tuple[str, float]:
    """``(text, cost)`` for the month; the events written out plainly when no model answers."""
    if not events:
        return "", 0.0
    lines = [f"{e.period_end.isoformat()}: {e.text}" for e in events]
    key = f"anthropic:{AI_SETTINGS.CROWD_ANALYST_CONFIG.model}"
    try:
        answer = await run_agent(model or persona_model(key), MONTH_PROMPT,
                                 json.dumps({"month": {"from": first.isoformat(), "to": last.isoformat()}, "days": lines}),
                                 max_tokens=AI_SETTINGS.CROWD_ANALYST_CONFIG.max_tokens, model_key=key)
        from app.config.pricing import estimate_cost_usd
        from app.people.grounding import extract_json_object
        text = str(json.loads(extract_json_object(answer.text)).get("month") or "").strip()
        return text or " ".join(lines), estimate_cost_usd(answer.answered_model, answer.input_tokens, answer.output_tokens,
                                                                    answer.cache_read_tokens, answer.cache_write_tokens)
    except Exception as exc:  # noqa: BLE001 - the month is still remembered, as its days
        logger.warning("society_month_failed first=%s: %r", first, exc)
        return " ".join(lines), 0.0


__all__ = ["society_month"]
