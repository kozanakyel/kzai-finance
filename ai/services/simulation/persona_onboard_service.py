"""LLM service that drafts a new person's card and voice (plan 019 stage 1, ``onboard``)."""
from __future__ import annotations

import json

from pydantic import BaseModel, Field

from ai.config.ai_settings import LLMModelServiceConfig
from ai.services.simulation.persona_decision_service import extract_json_object
from core.exceptions.errors import ExternalAPIError
from infra.libs.tracing import report_llm_usage, traceable

CARD_MIN_WORDS, CARD_MAX_WORDS = 40, 220


class OnboardDraft(BaseModel):
    card: str = Field(min_length=1)
    voice: str = ""

    @property
    def n_words(self) -> int:
        return len(self.card.split())


class PersonaOnboardService:
    """Drafts ``card.md`` and ``voice.md`` for one home folder.

    execute(prompt) expects the JSON string built by
    ``ai.prompts.simulation.persona_stack.build_onboard_prompt`` (the persona.yaml
    payload plus the archetype and sub-type texts). Returns ``OnboardDraft``; raises
    ``ExternalAPIError`` on an LLM or parse failure, or when the card is outside
    40–220 words. The draft is written to the folder by the CLI and reviewed by a
    person before a sync makes it the stored card.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(run_type="llm", name="persona_onboard_service", tags=["persona_onboard"], metadata={"version": "019"})
    async def execute(self, prompt: str) -> OnboardDraft:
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
            draft = OnboardDraft(card=str(parsed.get("card", "")).strip(), voice=str(parsed.get("voice", "") or "").strip())
            if not CARD_MIN_WORDS <= draft.n_words <= CARD_MAX_WORDS:
                raise ValueError(f"card has {draft.n_words} words; expected {CARD_MIN_WORDS}-{CARD_MAX_WORDS}")
            return draft
        except Exception as exc:
            raise ExternalAPIError(f"PersonaOnboardService failed: {exc}") from exc


__all__ = ["CARD_MAX_WORDS", "CARD_MIN_WORDS", "OnboardDraft", "PersonaOnboardService"]
