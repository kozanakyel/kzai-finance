"""LLM service for the Sunday reflection."""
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


class BeliefDraft(BaseModel):
    text: str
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

    def __init__(self, config: LLMModelServiceConfig, system_prompt: str, model_key: str | None = None,
                 model: Any = None) -> None:
        self.config = config
        self.system_prompt = system_prompt
        self.model_key = model_key or model_key_of(config)
        self._model = model
        self.answered_model = ""
        self._usage: dict[str, int] = {}

    @traceable(run_type="llm", name="persona_reflect_service", tags=["persona_reflect"], metadata={"version": JUDGEMENT_VERSION})
    async def execute(self, prompt: str) -> ReflectReply:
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
            beliefs = [str(b) for b in (parsed.get("beliefs") or []) if isinstance(b, (str, int, float))]
            from_facts = [str(f) for f in (parsed.get("from_facts") or [])]
            # Every line is kept as written, with the fact it names if it names one; nothing is checked.
            kept = [BeliefDraft(text=b.strip(), from_fact=(from_facts[i].strip() if i < len(from_facts) else ""))
                    for i, b in enumerate(beliefs) if b and b.strip()]
            return ReflectReply(beliefs=kept, note=str(parsed.get("note") or ""))
        except Exception as exc:
            raise ExternalAPIError(f"PersonaReflectService failed: {exc}") from exc

    def last_usage(self) -> dict:
        return dict(self._usage)


__all__ = ["BeliefDraft", "PersonaReflectService", "ReflectReply"]
