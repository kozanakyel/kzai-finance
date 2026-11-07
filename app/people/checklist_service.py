"""LLM service for one persona's daily decision."""
from __future__ import annotations

import json

from app.config.ai_settings import LLMModelServiceConfig
from app.people.grounding import extract_json_object
from app.finance.models import OrderSide
from app.people.models import PersonaDecision
from app.shared.errors import ExternalAPIError
from app.shared.logger import get_logger
from app.infra.services.tracing import report_llm_usage, traceable

logger = get_logger("ai.crowd.checklist")

class PersonaDecisionService:
    """Asks the configured model for a persona decision.

    execute(prompt) expects the JSON string produced by
    ``app.people.checklist_prompts.build_persona_user_prompt`` — the seven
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
                journal=str(parsed.get("journal", "") or "").strip(),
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
