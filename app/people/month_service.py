"""The month a person remembers, written on its last day, as a PydanticAI agent run."""
from __future__ import annotations

import json
from typing import Any

from app.config.ai_settings import LLMModelServiceConfig
from app.infra.llm.persona_agent import persona_model, run_agent
from app.infra.services.tracing import report_llm_usage, traceable
from app.people.decide_service import _UsageView, model_key_of
from app.people.grounding import extract_json_object
from app.shared.errors import ExternalAPIError


class PersonaMonthService:
    """``execute(prompt)`` takes the JSON from ``build_month_user_prompt`` and returns the month
    in the person's own words. Nothing is checked or cut."""

    def __init__(self, config: LLMModelServiceConfig, system_prompt: str, model_key: str | None = None,
                 model: Any = None) -> None:
        self.config = config
        self.system_prompt = system_prompt
        self.model_key = model_key or model_key_of(config)
        self._model = model
        self.answered_model = ""
        self._usage: dict[str, int] = {}

    @traceable(run_type="llm", name="persona_month_service", tags=["persona_month"], metadata={"version": "020"})
    async def execute(self, prompt: str) -> str:
        try:
            answer = await run_agent(
                self._model or persona_model(self.model_key), self.system_prompt, prompt,
                max_tokens=self.config.max_tokens, effort=self.config.reasoning_effort, model_key=self.model_key,
            )
            self._usage = {"input_tokens": answer.input_tokens, "output_tokens": answer.output_tokens,
                           "cache_read_tokens": answer.cache_read_tokens, "cache_write_tokens": answer.cache_write_tokens}
            self.answered_model = answer.answered_model
            report_llm_usage(_UsageView(self._usage, self.answered_model), self.config.model)
            text = str(json.loads(extract_json_object(answer.text)).get("month") or "").strip()
            if not text:
                raise ValueError("empty month")
            return text
        except Exception as exc:
            raise ExternalAPIError(f"PersonaMonthService failed: {exc}") from exc

    def last_usage(self) -> dict:
        return dict(self._usage)


__all__ = ["PersonaMonthService"]
