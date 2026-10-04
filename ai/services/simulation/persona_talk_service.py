"""LLM service for the evening group round (plan 019 stage 5, the ``talk`` task)."""
from __future__ import annotations

import json

from pydantic import BaseModel, Field

from ai.agents.simulation.decision_validator import input_numbers, _ground_text
from ai.config.ai_settings import LLMModelServiceConfig
from ai.services.simulation.persona_decision_service import extract_json_object
from core.exceptions.errors import ExternalAPIError
from infra.libs.tracing import report_llm_usage, traceable


class TalkReply(BaseModel):
    text: str = Field(max_length=280)
    cites: list[dict] = Field(default_factory=list)


class PersonaTalkService:
    """One group message in the person's voice.

    execute(prompt) expects the JSON string built by
    ``ai.prompts.simulation.persona_stack.build_talk_user_prompt`` (``me``, ``group``,
    ``thread``, ``my_decision_today``, ``market``). Returns ``TalkReply`` with every
    number in ``text`` present in the input; a message whose numbers are not in the
    input raises ``ExternalAPIError`` — the chain then stores nothing for that person.
    Words never move money.
    """

    def __init__(self, config: LLMModelServiceConfig, system_prompt: str) -> None:
        self.config = config
        self.system_prompt = system_prompt

    @traceable(run_type="llm", name="persona_talk_service", tags=["persona_talk"], metadata={"version": "019"})
    async def execute(self, prompt: str) -> TalkReply:
        try:
            kwargs = dict(
                system_prompt=self.system_prompt, user_prompt=prompt, model=self.config.model,
                max_tokens=self.config.max_tokens, response_format=self.config.response_format,
            )
            if self.config.reasoning_effort:
                kwargs["reasoning_effort"] = self.config.reasoning_effort
            raw = await self.config.service.create_chat_completion(**kwargs)
            report_llm_usage(self.config.service, self.config.model)
            parsed = json.loads(extract_json_object(raw))
            notes: list[str] = []
            text = _ground_text(str(parsed.get("text", "") or ""), input_numbers(json.loads(prompt)), "group message", notes)
            if not text:
                raise ValueError("; ".join(notes) or "empty message")
            cites = parsed.get("cites") or []
            return TalkReply(text=text, cites=[c for c in cites if isinstance(c, dict)][:4])
        except Exception as exc:
            raise ExternalAPIError(f"PersonaTalkService failed: {exc}") from exc

    def last_usage(self) -> dict:
        getter = getattr(self.config.service, "get_last_usage", None)
        usage = getter() if callable(getter) else None
        return usage or {}


__all__ = ["PersonaTalkService", "TalkReply"]
