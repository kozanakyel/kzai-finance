"""LLM service for one persona's daily decision (plan 015)."""
from __future__ import annotations

import json

from infra.libs.tracing import report_llm_usage, traceable

from ai.config.ai_settings import LLMModelServiceConfig
from core.domain.crowd import OrderSide, PersonaDecision
from core.exceptions.errors import ExternalAPIError
from core.llm.json_text import parse_json_object
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.persona")

def extract_json_object(text: str) -> str:
    """The JSON object in a text answer (for non-JSON-mode models), as a JSON string.

    Delegates to ``core.llm.json_text.parse_json_object`` (bare, fenced, or prose around
    it). When nothing decodes the text comes back unchanged, so the caller's
    ``json.loads`` raises exactly as before.
    """
    try:
        return json.dumps(parse_json_object(text), ensure_ascii=False, separators=(",", ":"))
    except ValueError:
        return text or ""


class PersonaDecisionService:
    """Asks the configured model for a persona decision.

    execute(prompt) expects the JSON string produced by
    ``ai.prompts.simulation.persona_prompts.build_persona_user_prompt`` — the seven
    fixed blocks ``me, market, sentiment, my_pages, social, wallet, my_journal``.

    Returns ``PersonaDecision``. Raises ``ExternalAPIError`` on any LLM or parse
    failure; the agent catches and substitutes a disclosed HOLD.
    """

    def __init__(self, config: LLMModelServiceConfig, system_prompt: str) -> None:
        self.config = config
        self.system_prompt = system_prompt

    @traceable(
        run_type="llm",
        name="persona_decision_service",
        tags=["persona_decision"],
        metadata={"version": "015"},
    )
    async def execute(self, prompt: str) -> PersonaDecision:
        try:
            kwargs = dict(
                system_prompt=self.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            if self.config.reasoning_effort:
                kwargs["reasoning_effort"] = self.config.reasoning_effort
            raw = await self.config.service.create_chat_completion(**kwargs)
            report_llm_usage(self.config.service, self.config.model)
            parsed = json.loads(extract_json_object(raw))
            action = str(parsed.get("action", "HOLD")).strip().upper()
            if action not in OrderSide.__members__:
                raise ValueError(f"unknown action {action!r}")
            size = float(parsed.get("size_pct", 0) or 0)
            decision = PersonaDecision(
                trigger=str(parsed.get("trigger", "none") or "none").strip()[:40],
                action=OrderSide(action),
                size_pct=max(0.0, min(100.0, size)),
                confidence=max(0.0, min(1.0, float(parsed.get("confidence", 0) or 0))),
                journal=str(parsed.get("journal", "") or "").strip()[:600],
            )
            if decision.action == OrderSide.HOLD:
                decision = decision.model_copy(update={"size_pct": 0.0})
            return decision
        except Exception as exc:
            raise ExternalAPIError(f"PersonaDecisionService failed: {exc}") from exc

    def last_usage(self) -> dict:
        getter = getattr(self.config.service, "get_last_usage", None)
        usage = getter() if callable(getter) else None
        return usage or {}
