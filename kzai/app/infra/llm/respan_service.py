"""Respan gateway client: one OpenAI-compatible endpoint for many providers' models.

Ready for later use; no pipeline calls it yet. Two rules hold on every request:

* ``disable_log: true`` is sent, so Respan keeps no prompt or completion text. Respan still
  stores a metadata row per call (model, tokens, cost, latency, status) for its billing;
  its docs offer no way to turn that off.
* No Respan tracing SDK and no Respan params beyond ``disable_log``. Traces stay in
  Langfuse (``app/infra/services/tracing.py``).
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from openai import NOT_GIVEN, AsyncOpenAI

from app.config.settings import settings
from app.infra.llm.enums import RespanModelEnums
from app.infra.llm.interfaces import IChatCompletionModel, ToolTurn

RESPAN_BASE_URL = "https://api.respan.ai/api"

# Sent as top-level body fields on every call. Respan ignores ``disable_log`` anywhere else
# (inside ``metadata``, as a JSON string), so it goes through ``extra_body``.
NO_LOG_BODY: dict[str, Any] = {"disable_log": True}


class RespanService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        default_model: str = settings.respan_model or RespanModelEnums.SUBQ_SAVANT_1_4.value,
        reasoning_effort: str | None = None,
    ):
        self.client = client or AsyncOpenAI(api_key=settings.respan_api_key, base_url=RESPAN_BASE_URL)
        self.default_model = default_model
        # SubQ Savant thinks long by default ("high"); "low" cut a research note's run time.
        self.reasoning_effort = reasoning_effort
        self._usage: dict[str, Any] | None = None

    @property
    def last_usage(self) -> dict[str, Any] | None:
        return self._usage

    @staticmethod
    def _normalize_usage(usage: Any | None) -> dict[str, Any]:
        if usage is None:
            return {}
        raw = usage.model_dump(exclude_none=True) if hasattr(usage, "model_dump") else dict(usage)
        details = raw.get("completion_tokens_details") or {}
        return {
            "input_tokens": raw.get("prompt_tokens"),
            "output_tokens": raw.get("completion_tokens"),
            "total_tokens": raw.get("total_tokens"),
            "reasoning_tokens": details.get("reasoning_tokens"),
            "raw": raw,
        }

    def _request(
        self,
        messages: list[dict[str, Any]],
        model: str | None,
        max_tokens: int,
        response_format: Any | None,
        temperature: float | None,
        reasoning_effort: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        effort = reasoning_effort or self.reasoning_effort
        return {
            "model": model or self.default_model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": NOT_GIVEN if temperature is None else temperature,
            "response_format": response_format if response_format is not None else NOT_GIVEN,
            "reasoning_effort": effort or NOT_GIVEN,
            "extra_body": dict(NO_LOG_BODY),
            **extra,
        }

    @staticmethod
    def _messages(system_prompt: str, user_prompt: str) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})
        return messages

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float | None = None,
    ) -> str:
        response = await self.client.chat.completions.create(
            **self._request(self._messages(system_prompt, user_prompt), model, max_tokens, response_format, temperature)
        )
        self._usage = self._normalize_usage(response.usage)
        return response.choices[0].message.content or ""

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        # Long answers should stream: Respan closed a non-streamed 12K-token call at ~300 s.
        stream = await self.client.chat.completions.create(
            **self._request(
                self._messages(system_prompt, user_prompt), model, max_tokens, response_format, temperature,
                stream=True, stream_options={"include_usage": True},
            )
        )
        async for chunk in stream:
            if chunk.usage:
                self._usage = self._normalize_usage(chunk.usage)
            for choice in chunk.choices:
                if choice.delta and choice.delta.content:
                    yield choice.delta.content

    async def create_tool_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float | None = None,
        reasoning_effort: str | None = None,
    ) -> ToolTurn:
        response = await self.client.chat.completions.create(
            **self._request(messages, model, max_tokens, response_format, temperature, reasoning_effort, tools=tools)
        )
        self._usage = self._normalize_usage(response.usage)
        choice = response.choices[0]
        message = choice.message
        tool_calls = [
            {"id": call.id, "name": call.function.name, "arguments": json.loads(call.function.arguments or "{}")}
            for call in (message.tool_calls or [])
        ]
        return ToolTurn(
            content=message.content or "",
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason or "stop",
            assistant_message=message.model_dump(exclude_none=True),
        )
