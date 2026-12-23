"""LLM service for the evening group round."""
from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from app.config.ai_settings import LLMModelServiceConfig
from app.infra.llm.persona_agent import persona_model, run_agent
from app.infra.services.tracing import report_llm_usage, traceable
from app.people.decide_service import _UsageView, model_key_of
from app.people.grounding import extract_json_object
from app.people.models import JUDGEMENT_VERSION
from app.shared.errors import ExternalAPIError


class TalkReply(BaseModel):
    text: str
    cites: list[dict] = Field(default_factory=list)


class PersonaTalkService:
    """One group message in the person's voice.

    execute(prompt) expects the JSON string built by
    ``app.people.stack.build_talk_user_prompt`` (``me``, ``group``,
    ``thread``, ``my_decision_today``, ``market``). Returns ``TalkReply`` with every
    number in ``text`` present in the input; a message whose numbers are not in the
    input raises ``ExternalAPIError`` — the chain then stores nothing for that person.
    Words never move money.
    """

    def __init__(self, config: LLMModelServiceConfig, system_prompt: str, model_key: str | None = None,
                 model: Any = None) -> None:
        self.config = config
        self.system_prompt = system_prompt
        self.model_key = model_key or model_key_of(config)
        self._model = model
        self.answered_model = ""
        self._usage: dict[str, int] = {}

    @traceable(run_type="llm", name="persona_talk_service", tags=["persona_talk"], metadata={"version": JUDGEMENT_VERSION})
    async def execute(self, prompt: str) -> TalkReply:
        try:
            answer = await run_agent(
                self._model or persona_model(self.model_key), self.system_prompt, prompt,
                max_tokens=self.config.max_tokens, effort=self.config.reasoning_effort, model_key=self.model_key,
            )
            self._usage = {"input_tokens": answer.input_tokens, "output_tokens": answer.output_tokens,
                           "cache_read_tokens": answer.cache_read_tokens, "cache_write_tokens": answer.cache_write_tokens}
            self.answered_model = answer.answered_model
            report_llm_usage(_UsageView(self._usage, self.answered_model), self.config.model)
            raw = answer.text
            parsed = json.loads(extract_json_object(raw))
            text = str(parsed.get("text", "") or "").strip()
            if not text:
                raise ValueError("empty message")
            cites = parsed.get("cites") or []
            return TalkReply(text=text, cites=[c for c in cites if isinstance(c, dict)])
        except Exception as exc:
            raise ExternalAPIError(f"PersonaTalkService failed: {exc}") from exc

    def last_usage(self) -> dict:
        return dict(self._usage)


__all__ = ["PersonaTalkService", "TalkReply"]
