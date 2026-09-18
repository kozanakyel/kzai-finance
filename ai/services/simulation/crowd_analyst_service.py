"""LLM service for the crowd analyst's daily note (plan 015 follow-up)."""
from __future__ import annotations

import json

from infra.libs.tracing import report_llm_usage, traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.simulation.crowd_narrative import FIXED_DISCLAIMER, CrowdNarrative
from ai.services.simulation.persona_decision_service import extract_json_object
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.crowd_analyst")


class CrowdAnalystService:
    """Explains the crowd's numbers. Never votes.

    execute(prompt) expects the JSON string built by
    ``ai.prompts.simulation.crowd_analyst_prompt.build_crowd_analyst_prompt``.
    Returns ``CrowdNarrative``; raises ``ExternalAPIError`` on LLM or parse failure
    (the chain catches it and stores an empty narrative with the reason).
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="crowd_analyst_service",
        tags=["crowd_analyst"],
        metadata={"version": "015"},
    )
    async def execute(self, prompt: str) -> CrowdNarrative:
        try:
            kwargs = dict(
                system_prompt=self.config.system_prompt,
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
            watch = parsed.get("watch_tomorrow") or []
            if isinstance(watch, str):
                watch = [watch]
            return CrowdNarrative(
                market_maker_read=str(parsed.get("market_maker_read", "") or "").strip(),
                game_theory_read=str(parsed.get("game_theory_read", "") or "").strip(),
                crowd_read=str(parsed.get("crowd_read", "") or "").strip(),
                what_changed=str(parsed.get("what_changed", "") or "").strip(),
                watch_tomorrow=[str(w).strip() for w in watch if str(w).strip()][:4],
                disclaimer=FIXED_DISCLAIMER,
                model=self.config.model,
            )
        except Exception as exc:
            raise ExternalAPIError(f"CrowdAnalystService failed: {exc}") from exc
