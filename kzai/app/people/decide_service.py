"""One person's judgement decision, as a PydanticAI agent run.

The person's prompt stack is the system prompt, the day is the user message, and the tools the
person holds are the agent's tools: the model chooses which to call, reads each result and
answers with the decide JSON. Nothing the person says is checked against the input (owner,
2026-11-08); the answer is parsed and sized by ``validate_decision``.
"""
from __future__ import annotations

import json
from typing import Any

from pydantic_ai import Tool

from app.config.ai_settings import LLMModelServiceConfig
from app.infra.llm.persona_agent import persona_model, run_agent
from app.infra.services.tracing import report_llm_usage, traceable
from app.people.grounding import extract_json_object
from app.people.models import JUDGEMENT_VERSION
from app.people.tools import ToolRunner
from app.people.validator import ValidationResult, validate_decision
from app.shared.errors import ExternalAPIError


class UngroundedAnswer(ExternalAPIError):
    """Kept for callers that still catch it; nothing raises it since answers are not checked."""

    def __init__(self, raw: str, result: ValidationResult) -> None:
        super().__init__("; ".join(result.errors)[:300])
        self.raw = raw
        self.result = result


class _UsageView:
    """What ``report_llm_usage`` reads: the tokens and who answered."""

    def __init__(self, usage: dict, answered_model: str) -> None:
        self._usage, self.answered_model = usage, answered_model
        self.current_provider = answered_model.split(":", 1)[0] if answered_model else ""

    def get_last_usage(self) -> dict:
        return self._usage


def model_key_of(config: LLMModelServiceConfig) -> str:
    """``provider:model`` for a config whose service is the Claude wrapper or an OpenAI adapter."""
    name = type(config.service).__name__.lower()
    provider = "anthropic" if ("claude" in name or "anthropic" in name) else "openai"
    return f"{provider}:{config.model}"


class PersonaDecideService:
    """Runs the person's decide agent and parses the answer.

    ``execute(prompt)`` takes the JSON from ``build_decide_user_prompt``. With a ``ToolRunner``
    the tools named in ``tool_schemas`` are offered; every call goes through the runner (which
    records it) and its result is added to the ``tool_results`` block. Returns a
    ``PersonaDecision``; raises ``ExternalAPIError`` when no model could answer or the answer
    is not JSON. ``model`` replaces the provider model (tests use PydanticAI's FunctionModel).
    """

    def __init__(
        self,
        config: LLMModelServiceConfig,
        system_prompt: str,
        tool_runner: ToolRunner | None = None,
        tool_schemas: list[dict] | None = None,
        model_key: str | None = None,
        model: Any = None,
    ) -> None:
        self.config = config
        self.system_prompt = system_prompt
        self.tool_runner = tool_runner
        self.tool_schemas = list(tool_schemas or [])
        self.model_key = model_key or model_key_of(config)
        self._model = model
        self.last_notes: list[str] = []
        self.tool_results: list[dict] = []
        self.answered_model = ""
        self._usage: dict[str, int] = {}

    @staticmethod
    def _payload_of(prompt: str) -> dict:
        data = json.loads(prompt)
        return data.get("input", data) if isinstance(data, dict) and "your_previous_answer" in data else data

    async def _call(self, name: str, arguments: dict) -> str:
        assert self.tool_runner is not None
        result = await self.tool_runner.call(name, arguments)
        self.tool_results.append({"tool": name, "arguments": arguments, "result": result})
        return result

    def _tools(self) -> list[Tool]:
        if self.tool_runner is None:
            return []

        async def read_section(name: str) -> str:
            return await self._call("read_section", {"name": name})

        async def price_history(days: int) -> str:
            return await self._call("price_history", {"days": days})

        async def my_history(n: int) -> str:
            return await self._call("my_history", {"n": n})

        async def read_feed() -> str:
            return await self._call("read_feed", {})

        async def web_search(query: str) -> str:
            return await self._call("web_search", {"query": query})

        async def open_notebook(from_date: str, to_date: str) -> str:
            return await self._call("open_notebook", {"from_date": from_date, "to_date": to_date})

        functions = {f.__name__: f for f in (read_section, price_history, my_history, read_feed, web_search, open_notebook)}
        offered = []
        for schema in self.tool_schemas:
            fn = schema.get("function", schema)
            if fn.get("name") in functions:
                offered.append(Tool(functions[fn["name"]], name=fn["name"], description=fn.get("description") or None,
                                    takes_ctx=False))
        return offered

    @traceable(run_type="llm", name="persona_decide_service", tags=["persona_decide"], metadata={"version": JUDGEMENT_VERSION})
    async def execute(self, prompt: str):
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
        return result.decision

    def last_usage(self) -> dict:
        return dict(self._usage)


__all__ = ["PersonaDecideService", "UngroundedAnswer", "model_key_of"]
