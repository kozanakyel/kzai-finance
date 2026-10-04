"""LLM service for one person's judgement decision (plan 019 stage 3; tools since stage 4)."""
from __future__ import annotations

import json
from typing import Any

from ai.agents.simulation.decision_validator import ValidationResult, validate_decision
from ai.agents.simulation.persona_tools import MAX_TOOL_CALLS, ToolRunner
from ai.config.ai_settings import LLMModelServiceConfig
from ai.services.simulation.persona_decision_service import extract_json_object
from core.exceptions.errors import ExternalAPIError
from infra.libs.tracing import report_llm_usage, traceable


class UngroundedAnswer(ExternalAPIError):
    """The model answered, but its evidence could not be checked against the input.
    Carries the raw answer and the errors so the agent can run its one repair turn."""

    def __init__(self, raw: str, result: ValidationResult) -> None:
        super().__init__("; ".join(result.errors)[:300])
        self.raw = raw
        self.result = result


class PersonaDecideService:
    """Asks the configured model for a judgement decision and validates it.

    execute(prompt) expects the JSON string produced by
    ``ai.prompts.simulation.persona_stack.build_decide_user_prompt`` (blocks
    ``me, market, sentiment, my_pages, feed, wallet, my_standing_orders, my_experience,
    my_journal, tool_results``) — or a repair prompt from ``build_repair_prompt``, whose
    ``input`` key holds the same object. The person's conviction -> size table comes
    from ``me.sizes`` inside that input.

    With a ``ToolRunner`` and tool schemas (stage 4) the call is a loop: the model may
    ask for tools, each result is appended to the transcript and to the ``tool_results``
    block the validator checks quotes against, and after ``MAX_TOOL_CALLS`` the tools are
    withdrawn so the next turn is the answer. Token usage is summed over the loop.

    Returns ``PersonaDecision`` (``grounding_ok=True``). Raises ``UngroundedAnswer`` when
    the evidence fails the validator (the agent repairs once, then records a flagged
    HOLD) and ``ExternalAPIError`` on any LLM or parse failure. Services never fall back.
    """

    def __init__(
        self,
        config: LLMModelServiceConfig,
        system_prompt: str,
        tool_runner: ToolRunner | None = None,
        tool_schemas: list[dict] | None = None,
    ) -> None:
        self.config = config
        self.system_prompt = system_prompt
        self.tool_runner = tool_runner
        self.tool_schemas = list(tool_schemas or [])
        self.last_notes: list[str] = []
        self.tool_results: list[dict] = []
        self._usage: dict[str, int] = {}

    @staticmethod
    def _payload_of(prompt: str) -> dict:
        data = json.loads(prompt)
        return data.get("input", data) if isinstance(data, dict) and "your_previous_answer" in data else data

    def _add_usage(self) -> None:
        getter = getattr(self.config.service, "get_last_usage", None)
        usage = (getter() if callable(getter) else None) or {}
        for key in ("input_tokens", "output_tokens"):
            self._usage[key] = self._usage.get(key, 0) + int(usage.get(key) or usage.get("prompt_tokens" if key == "input_tokens" else "completion_tokens") or 0)

    async def _plain_turn(self, prompt: str) -> str:
        kwargs: dict[str, Any] = dict(
            system_prompt=self.system_prompt, user_prompt=prompt, model=self.config.model,
            max_tokens=self.config.max_tokens, response_format=self.config.response_format,
        )
        if self.config.reasoning_effort:
            kwargs["reasoning_effort"] = self.config.reasoning_effort
        try:
            raw = await self.config.service.create_chat_completion(**kwargs)
        except Exception as exc:  # noqa: BLE001 - one specific, stochastic provider error is retried once
            # gpt-oss-20b on Groq sometimes emits a tool call although no tool was offered
            # (seen 2026-10-04: "Tool choice is none, but model called a tool"). One retry.
            if "called a tool" not in str(exc):
                raise
            raw = await self.config.service.create_chat_completion(**kwargs)
        report_llm_usage(self.config.service, self.config.model)
        self._add_usage()
        return raw

    async def _tool_loop(self, prompt: str) -> str:
        """Turns with tools until the model answers or the budget is gone; the last turn
        is always taken without tools so an answer comes back."""
        assert self.tool_runner is not None
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": prompt},
        ]
        raw = ""
        for _ in range(MAX_TOOL_CALLS + 1):
            offer = self.tool_schemas if len(self.tool_runner.calls) < MAX_TOOL_CALLS else []
            turn = await self.config.service.create_tool_turn(
                messages, offer, model=self.config.model, max_tokens=self.config.max_tokens,
                response_format=self.config.response_format if not offer else None,
                reasoning_effort=self.config.reasoning_effort,
            )
            report_llm_usage(self.config.service, self.config.model)
            self._add_usage()
            if not turn.tool_calls:
                raw = turn.content
                break
            messages.append(turn.assistant_message or {"role": "assistant", "content": turn.content})
            for call in turn.tool_calls:
                result = await self.tool_runner.call(call["name"], call.get("arguments") or {})
                self.tool_results.append({"tool": call["name"], "arguments": call.get("arguments") or {}, "result": result})
                messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})
        if not raw:
            raise ValueError("the model never answered inside the tool loop")
        return raw

    @traceable(run_type="llm", name="persona_decide_service", tags=["persona_decide"], metadata={"version": "019"})
    async def execute(self, prompt: str):
        self._usage = {}
        try:
            if self.tool_runner is not None and self.tool_schemas:
                raw = await self._tool_loop(prompt)
            else:
                raw = await self._plain_turn(prompt)
            parsed = json.loads(extract_json_object(raw))
            if not isinstance(parsed, dict):
                raise ValueError("answer is not a JSON object")
            payload = dict(self._payload_of(prompt))
            if self.tool_results:
                payload["tool_results"] = list(payload.get("tool_results") or []) + self.tool_results
            sizes = (payload.get("me") or {}).get("sizes")
            result = validate_decision(parsed, payload, sizes)
        except Exception as exc:
            raise ExternalAPIError(f"PersonaDecideService failed: {exc}") from exc
        self.last_notes = list(result.notes)
        if not result.ok:
            raise UngroundedAnswer(raw, result)
        return result.decision

    def last_usage(self) -> dict:
        if self._usage:
            return dict(self._usage)
        getter = getattr(self.config.service, "get_last_usage", None)
        usage = getter() if callable(getter) else None
        return usage or {}


__all__ = ["PersonaDecideService", "UngroundedAnswer"]
