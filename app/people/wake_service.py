"""One person's wake-up, as a PydanticAI agent run with their tools. Words only."""
from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.infra.llm.persona_agent import persona_model, run_agent
from app.infra.services.tracing import report_llm_usage, traceable
from app.people.decide_service import PersonaDecideService, _UsageView
from app.people.grounding import extract_json_object
from app.people.models import FollowChange
from app.people.outlook import clean_outlook
from app.shared.errors import ExternalAPIError


class WakeWords(BaseModel):
    note: str = ""
    expected: str | None = None
    post: str | None = None
    dm: dict | None = None
    follow: FollowChange | None = None
    unfollow: FollowChange | None = None
    tool_calls: list[dict] = Field(default_factory=list)


def _change(raw) -> FollowChange | None:
    if not isinstance(raw, dict) or not str(raw.get("code", "")).strip():
        return None
    return FollowChange(code=str(raw["code"]).strip(), why=str(raw.get("why", "") or "").strip())


class PersonaWakeService(PersonaDecideService):
    """``execute(prompt)`` takes the JSON from ``build_wake_user_prompt`` and returns ``WakeWords``.
    Tools work as in the decide call; nothing the person says is checked."""

    @traceable(run_type="llm", name="persona_wake_service", tags=["persona_wake"], metadata={"version": "022"})
    async def execute(self, prompt: str) -> WakeWords:  # type: ignore[override]
        self._usage = {}
        try:
            answer = await run_agent(
                self._model or persona_model(self.model_key), self.system_prompt, prompt, tools=self._tools(),
                max_tokens=self.config.max_tokens, effort=self.config.reasoning_effort, model_key=self.model_key,
            )
            self._usage = {"input_tokens": answer.input_tokens, "output_tokens": answer.output_tokens,
                           "cache_read_tokens": answer.cache_read_tokens, "cache_write_tokens": answer.cache_write_tokens}
            self.answered_model = answer.answered_model
            report_llm_usage(_UsageView(self._usage, self.answered_model), self.config.model)
            parsed = json.loads(extract_json_object(answer.text))
            dm = parsed.get("dm")
            return WakeWords(
                note=str(parsed.get("note") or "").strip(),
                expected=clean_outlook(parsed.get("expected")),
                post=(str(parsed.get("post") or "").strip() or None),
                dm=dm if isinstance(dm, dict) and dm.get("to") and dm.get("text") else None,
                follow=_change(parsed.get("follow")),
                unfollow=_change(parsed.get("unfollow")),
                tool_calls=list(self.tool_results),
            )
        except Exception as exc:
            raise ExternalAPIError(f"PersonaWakeService failed: {exc}") from exc


__all__ = ["PersonaWakeService", "WakeWords"]
