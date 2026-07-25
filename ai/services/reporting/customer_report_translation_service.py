"""Post-hoc translation for the customer behavioral report narrative (plan 011).

Shares ``TRANSLATION_SYSTEM_PROMPT`` with the Phase-1 report translator so the
preserve rules (tickers, numbers, labels, proper nouns) cannot drift apart, and
inherits its contract: **this service never raises** — any failure returns the
English narrative unchanged so the report still ships.
"""
from __future__ import annotations

import json

from langsmith import traceable

from ai.schemas.reporting.customer_narrative import CustomerNarrative
from infra.libs.logger import get_logger
from infra.llm.openai_service import OpenAIService

logger = get_logger("ai.services.reporting.customer_translation")

_TEXT_FIELDS = (
    "executive_summary",
    "market_reading",
    "simulation_reading",
    "engine_reading",
    "risk_note",
)
_LIST_FIELDS = ("observations", "recommendations")


class CustomerReportTranslationService:
    """Translate a CustomerNarrative into a target language.

    execute(prompt) expects ``json.dumps({"narrative": <CustomerNarrative dict>,
    "target_language": str}, ensure_ascii=False)``. Returns the translated
    narrative, or the original on any failure (silent graceful degradation).
    """

    def __init__(self, openai_service: OpenAIService | None = None) -> None:
        self.openai_service = openai_service or OpenAIService()

    @traceable(
        run_type="llm",
        name="customer_report_translation_service",
        tags=["customer_report", "report_translation"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> CustomerNarrative:
        from ai.prompts.reporting.translation_prompt import (
            TRANSLATION_SYSTEM_PROMPT,
            build_translation_prompt,
        )

        params = json.loads(prompt)
        narrative = CustomerNarrative(**params["narrative"])
        target_language = params["target_language"]
        if target_language == "en":
            return narrative

        payload = {f: getattr(narrative, f) for f in _TEXT_FIELDS}
        payload.update({f: list(getattr(narrative, f)) for f in _LIST_FIELDS})

        try:
            raw = await self.openai_service.create_chat_completion(
                system_prompt=TRANSLATION_SYSTEM_PROMPT,
                user_prompt=build_translation_prompt(
                    json.dumps(payload, ensure_ascii=False, indent=2),
                    target_language,
                ),
                max_tokens=32000,
                response_format={"type": "json_object"},
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "CustomerReportTranslationService"})
            translated = json.loads(raw)
        except Exception as exc:
            logger.warning(
                {
                    "message": "customer_report_translation_failed",
                    "language": target_language,
                    "error": str(exc),
                }
            )
            return narrative

        update: dict = {"language": target_language}
        for field in _TEXT_FIELDS:
            value = translated.get(field)
            if isinstance(value, str) and value.strip():
                update[field] = value
        for field in _LIST_FIELDS:
            value = translated.get(field)
            original = getattr(narrative, field)
            if isinstance(value, list) and len(value) == len(original):
                update[field] = [str(v) for v in value]
        return narrative.model_copy(update=update)
