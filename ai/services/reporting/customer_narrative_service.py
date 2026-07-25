"""LLM service for the customer behavioral report narrative (plan 011)."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.reporting.customer_narrative import CustomerNarrative
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.reporting.customer_narrative")


class CustomerNarrativeService:
    """Writes the report's prose sections around pre-computed facts.

    execute(prompt) expects ``json.dumps({"facts": {...}}, ensure_ascii=False)``
    (built by ``build_customer_narrative_prompt``). Returns ``CustomerNarrative``
    in English. Raises ``ExternalAPIError`` on failure — the agent holds the
    fallback, mirroring the ReportWriter/ReportAgent split.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="customer_narrative_service",
        tags=["customer_report"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> CustomerNarrative:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "CustomerNarrativeService"})
            parsed = json.loads(raw)
            # The model owns only the prose keys; provenance fields are ours.
            parsed.pop("language", None)
            parsed.pop("fallback", None)
            return CustomerNarrative(**parsed, language="en", fallback=False)
        except Exception as exc:
            raise ExternalAPIError(f"CustomerNarrativeService failed: {exc}") from exc
