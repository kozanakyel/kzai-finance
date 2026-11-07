"""LLM service for the Sunday reflection."""
from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.config.ai_settings import LLMModelServiceConfig
from app.infra.services.tracing import report_llm_usage, traceable
from app.people.grounding import extract_json_object, ground_text, input_numbers
from app.people.memory import beliefs_grounded
from app.shared.errors import ExternalAPIError

MAX_BELIEFS = 3


class BeliefDraft(BaseModel):
    text: str = Field(max_length=280)
    from_fact: str


class ReflectReply(BaseModel):
    beliefs: list[BeliefDraft] = Field(default_factory=list)
    note: str = ""


class PersonaReflectService:
    """One to three beliefs for the coming week, each written from a fact of my own.

    execute(prompt) expects the JSON string built by
    ``app.people.stack.build_reflect_user_prompt`` (``me``,
    ``my_experience``, ``my_beliefs``, ``my_journal``, ``week``). Returns ``ReflectReply``;
    a belief whose ``from_fact`` is not one of the ``my_experience`` facts, or whose
    numbers are not in the input, is dropped (``app/people/memory.py::beliefs_grounded``).
    An empty reply is allowed — the person then keeps last week's beliefs. Beliefs are
    words: they never change caps, reflexes or sizes.
    """

    def __init__(self, config: LLMModelServiceConfig, system_prompt: str) -> None:
        self.config = config
        self.system_prompt = system_prompt

    @traceable(run_type="llm", name="persona_reflect_service", tags=["persona_reflect"], metadata={"version": "019"})
    async def execute(self, prompt: str) -> ReflectReply:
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
            payload = json.loads(prompt)
            facts = [str(f) for f in (payload.get("my_experience") or [])]
            beliefs = [str(b) for b in (parsed.get("beliefs") or []) if isinstance(b, (str, int, float))]
            from_facts = [str(f) for f in (parsed.get("from_facts") or [])]
            pairs = beliefs_grounded(zip(beliefs, from_facts), facts)
            numbers = input_numbers(payload)
            notes: list[str] = []
            kept: list[BeliefDraft] = []
            for text, fact in pairs:
                grounded = ground_text(text, numbers, "belief", notes)
                if grounded:
                    kept.append(BeliefDraft(text=grounded, from_fact=fact))
            return ReflectReply(beliefs=kept[:MAX_BELIEFS], note=str(parsed.get("note") or ""))
        except Exception as exc:
            raise ExternalAPIError(f"PersonaReflectService failed: {exc}") from exc

    def last_usage(self) -> dict:
        getter = getattr(self.config.service, "get_last_usage", None)
        usage = getter() if callable(getter) else None
        return usage or {}


__all__ = ["MAX_BELIEFS", "BeliefDraft", "PersonaReflectService", "ReflectReply"]
