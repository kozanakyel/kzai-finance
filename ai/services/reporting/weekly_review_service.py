"""LLM service for the weekly evaluation review narrative (plan 013)."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.reporting.weekly_review import WeeklyReview
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.reporting.weekly_review")


class WeeklyReviewService:
    """Writes the weekly review's prose sections around pre-computed facts.

    execute(prompt) expects ``json.dumps({"facts": {...}}, ensure_ascii=False)``
    (built by ``build_weekly_review_prompt``). Returns ``WeeklyReview`` in
    English. Raises ``ExternalAPIError`` on failure — the agent holds the
    fallback, mirroring the CustomerNarrative service/agent split.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="weekly_review_service",
        tags=["weekly_report"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> WeeklyReview:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "WeeklyReviewService"})
            parsed = json.loads(raw)
            # The model owns only the prose keys; provenance fields are ours.
            parsed.pop("language", None)
            parsed.pop("fallback", None)
            return WeeklyReview(**parsed, language="en", fallback=False)
        except Exception as exc:
            raise ExternalAPIError(f"WeeklyReviewService failed: {exc}") from exc
