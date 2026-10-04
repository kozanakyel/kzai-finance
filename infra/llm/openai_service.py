"""OpenAI implementation of chat completion service interface."""

from __future__ import annotations

import json

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI, NOT_GIVEN

from core.config.settings import settings
from core.exceptions.errors import ExternalAPIError
from core.llm.enums import OpenAIModelEnums
from core.llm.interfaces import IChatCompletionModel, ToolTurn
from infra.libs.logger import get_logger

logger = get_logger("infra.llm.openai")


@dataclass(slots=True)
class OpenAIResponseResult:
    text: str
    response_id: str | None
    model: str | None
    usage: dict[str, Any]
    citations: list[dict[str, str]]
    tool_calls: list[dict[str, Any]]
    raw_response: Any


class OpenAIService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        default_model: str = settings.openai_model or OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
    ):
        self.client = client or AsyncOpenAI(api_key=settings.openai_api_key)
        self.default_model = default_model
        self._usage: dict[str, Any] | None = None
        self._last_response: OpenAIResponseResult | None = None

    @staticmethod
    def _is_gpt5_family(model_name: str) -> bool:
        return model_name.startswith("gpt-5")

    @staticmethod
    def _resolve_chat_temperature(model_name: str, temperature: float) -> float:
        if model_name.startswith("gpt-5-mini") or model_name.startswith("gpt-5-nano"):
            return 1.0
        return temperature

    @staticmethod
    def _normalize_usage(usage: Any | None) -> dict[str, Any]:
        if usage is None:
            return {}
        if hasattr(usage, "model_dump"):
            raw = usage.model_dump(exclude_none=True)
        elif isinstance(usage, dict):
            raw = usage
        else:
            raw = {}
        # The two APIs name this differently: the Responses API returns
        # `output_tokens_details`, chat completions returns `completion_tokens_details`.
        # Reading only the first made `reasoning_tokens` permanently None for every
        # `create_chat_completion` caller — which is precisely the number that
        # explains an empty response, so the one diagnostic that mattered was blank.
        output_details = (
            raw.get("output_tokens_details")
            or raw.get("completion_tokens_details")
            or {}
        )
        return {
            "input_tokens": raw.get("input_tokens") or raw.get("prompt_tokens"),
            "output_tokens": raw.get("output_tokens") or raw.get("completion_tokens"),
            "total_tokens": raw.get("total_tokens"),
            "reasoning_tokens": output_details.get("reasoning_tokens"),
            "raw": raw,
        }

    @staticmethod
    def _to_plain_dict(value: Any) -> dict[str, Any]:
        if value is None:
            return {}
        if hasattr(value, "model_dump"):
            return value.model_dump(exclude_none=True)
        if isinstance(value, dict):
            return value
        return {}

    def get_last_usage(self) -> dict[str, Any] | None:
        return self._usage

    def get_last_response(self) -> OpenAIResponseResult | None:
        return self._last_response

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
    ) -> str:
        resolved_model = model or self.default_model
        resolved_temperature = self._resolve_chat_temperature(resolved_model, temperature)
        # Plan 015: persona calls run the gpt-5 family at low effort. Measured
        # 2026-09-17: 'low' follows ordered triggers 8/8, 'minimal' 3/8.
        effort_kw = (
            {"reasoning_effort": reasoning_effort}
            if reasoning_effort and self._is_gpt5_family(resolved_model)
            else {}
        )
        response = await self.client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_completion_tokens=max_tokens,
            response_format=(
                response_format if response_format is not None else NOT_GIVEN
            ),
            temperature=resolved_temperature,
            **effort_kw,
        )
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        finish_reason = response.choices[0].finish_reason if response.choices else "no_choices"
        content = (response.choices[0].message.content or "").strip() if response.choices else ""
        logger.debug(
            "OpenAI chat finish_reason=%s content_len=%d reasoning_tokens=%s",
            finish_reason, len(content), self._usage.get("reasoning_tokens"),
        )

        # An empty completion is a failure, not a result. Returning "" let every
        # caller's `json.loads` report "Expecting value: line 1 column 1 (char 0)" —
        # a message that describes the symptom and hides the cause. The usual cause
        # is `finish_reason="length"` on a reasoning model whose budget was consumed
        # before it emitted anything (see MIN_COMPLETION_TOKENS in ai/config).
        if not content:
            raise ExternalAPIError(
                f"OpenAI returned no content (model={resolved_model}, "
                f"finish_reason={finish_reason}, max_completion_tokens={max_tokens}, "
                f"output_tokens={self._usage.get('output_tokens')}, "
                f"reasoning_tokens={self._usage.get('reasoning_tokens')}). "
                f"If finish_reason is 'length', the token budget was exhausted by "
                f"reasoning before any output was produced — raise max_tokens."
            )
        return content

    async def create_tool_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
    ) -> ToolTurn:
        """Plan 019 stage 4: one chat-completions turn with function tools over a transcript."""
        resolved_model = model or self.default_model
        effort_kw = (
            {"reasoning_effort": reasoning_effort}
            if reasoning_effort and self._is_gpt5_family(resolved_model)
            else {}
        )
        response = await self.client.chat.completions.create(
            model=resolved_model,
            messages=messages,
            tools=tools if tools else NOT_GIVEN,
            tool_choice="auto" if tools else NOT_GIVEN,
            max_completion_tokens=max_tokens,
            response_format=response_format if response_format is not None else NOT_GIVEN,
            temperature=self._resolve_chat_temperature(resolved_model, temperature),
            **effort_kw,
        )
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        choice = response.choices[0]
        message = choice.message
        calls = []
        for tc in getattr(message, "tool_calls", None) or []:
            try:
                arguments = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = {"_raw": tc.function.arguments}
            calls.append({"id": tc.id, "name": tc.function.name, "arguments": arguments})
        assistant = {"role": "assistant", "content": message.content or ""}
        if calls:
            assistant["tool_calls"] = [
                {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)}}
                for c in calls
            ]
        return ToolTurn(content=(message.content or "").strip(), tool_calls=calls,
                        finish_reason=choice.finish_reason or "stop", assistant_message=assistant)

    async def create_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 8192,
        temperature: float = 0.7,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = "auto",
        include: list[str] | None = None,
        max_tool_calls: int | None = None,
        store: bool | None = None,
        previous_response_id: str | None = None,
        reasoning_effort: str | None = None,
    ) -> OpenAIResponseResult:
        resolved_model = model or self.default_model
        resolved_temperature = self._resolve_chat_temperature(resolved_model, temperature)
        temperature_param = (
            resolved_temperature
            if not resolved_model.startswith(OpenAIModelEnums.GPT_5_2.value)
            else NOT_GIVEN
        )

        response = await self.client.responses.create(
            model=resolved_model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_output_tokens=max_output_tokens,
            temperature=temperature_param,
            tools=tools if tools else NOT_GIVEN,
            tool_choice=tool_choice if tools and tool_choice is not None else NOT_GIVEN,
            include=include if include else NOT_GIVEN,
            max_tool_calls=max_tool_calls if max_tool_calls is not None else NOT_GIVEN,
            store=store if store is not None else NOT_GIVEN,
            previous_response_id=(
                previous_response_id if previous_response_id is not None else NOT_GIVEN
            ),
            reasoning=(
                {"effort": reasoning_effort}
                if self._is_gpt5_family(resolved_model) and reasoning_effort
                else NOT_GIVEN
            ),
        )

        result = self._to_response_result(response)
        self._usage = result.usage
        self._last_response = result
        return result

    async def create_web_search_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 8192,
        allowed_domains: list[str] | None = None,
        user_location: dict[str, Any] | None = None,
        external_web_access: bool | None = None,
        include_sources: bool = True,
        reasoning_effort: str | None = "medium",
        max_tool_calls: int = 2,
    ) -> OpenAIResponseResult:
        web_search_tool: dict[str, Any] = {"type": "web_search"}
        if allowed_domains:
            web_search_tool["filters"] = {"allowed_domains": allowed_domains}
        if user_location:
            web_search_tool["user_location"] = user_location
        if external_web_access is not None:
            web_search_tool["external_web_access"] = external_web_access

        include = ["web_search_call.action.sources"] if include_sources else None
        return await self.create_response(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=max_output_tokens,
            tools=[web_search_tool],
            include=include,
            reasoning_effort=reasoning_effort,
            max_tool_calls=max_tool_calls,
        )

    async def create_file_search_response(
        self,
        system_prompt: str,
        user_prompt: str,
        vector_store_ids: list[str],
        model: str | None = None,
        max_output_tokens: int = 8192,
        reasoning_effort: str | None = "medium",
        max_tool_calls: int = 1,
    ) -> OpenAIResponseResult:
        return await self.create_response(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=max_output_tokens,
            tools=[{"type": "file_search", "vector_store_ids": vector_store_ids}],
            reasoning_effort=reasoning_effort,
            max_tool_calls=max_tool_calls,
        )

    def _to_response_result(self, response: Any) -> OpenAIResponseResult:
        text = (getattr(response, "output_text", None) or "").strip()
        citations: list[dict[str, str]] = []
        tool_calls: list[dict[str, Any]] = []
        output_items = getattr(response, "output", None) or []

        if not text:
            text_parts: list[str] = []
            for item in output_items:
                if getattr(item, "type", None) != "message":
                    continue
                for content_part in getattr(item, "content", None) or []:
                    if getattr(content_part, "type", None) == "output_text":
                        part_text = getattr(content_part, "text", None) or ""
                        if part_text:
                            text_parts.append(part_text)
            text = "".join(text_parts).strip()

        for item in output_items:
            item_type = getattr(item, "type", None)
            if item_type == "message":
                for content_part in getattr(item, "content", None) or []:
                    annotations = getattr(content_part, "annotations", None) or []
                    for annotation in annotations:
                        annotation_type = getattr(annotation, "type", None)
                        if annotation_type != "url_citation":
                            continue
                        citation = {
                            "url": getattr(annotation, "url", "") or "",
                            "title": getattr(annotation, "title", "") or "",
                        }
                        if citation["url"]:
                            citations.append(citation)
            elif isinstance(item_type, str) and item_type.endswith("_call"):
                tool_call = {
                    "id": getattr(item, "id", None),
                    "type": item_type,
                    "status": getattr(item, "status", None),
                }
                action_payload = self._to_plain_dict(getattr(item, "action", None))
                if action_payload:
                    tool_call["action"] = action_payload
                    if "sources" in action_payload:
                        tool_call["sources"] = action_payload["sources"]
                tool_calls.append(tool_call)

        usage = self._normalize_usage(getattr(response, "usage", None))
        return OpenAIResponseResult(
            text=text,
            response_id=getattr(response, "id", None),
            model=getattr(response, "model", None),
            usage=usage,
            citations=citations,
            tool_calls=tool_calls,
            raw_response=response,
        )

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        resolved_model = model or self.default_model
        resolved_temperature = self._resolve_chat_temperature(resolved_model, temperature)
        stream = await self.client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
            max_tokens=max_tokens,
            response_format=(
                response_format if response_format is not None else NOT_GIVEN
            ),
            temperature=resolved_temperature,
        )
        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if not content:
                continue
            for line in re.findall(r"[^\n]+|\n", content):
                yield line

    async def stream_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 8192,
        temperature: float = 0.7,
        tools: list[dict[str, Any]] | None = None,
        include: list[str] | None = None,
        max_tool_calls: int | None = None,
        reasoning_effort: str | None = None,
    ) -> AsyncIterator[str]:
        resolved_model = model or self.default_model
        resolved_temperature = self._resolve_chat_temperature(resolved_model, temperature)
        temperature_param = (
            resolved_temperature
            if not resolved_model.startswith(OpenAIModelEnums.GPT_5_2.value)
            else NOT_GIVEN
        )

        text_emitted = False
        final_response = None

        async with self.client.responses.stream(
            model=resolved_model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_output_tokens=max_output_tokens,
            temperature=temperature_param,
            tools=tools if tools else NOT_GIVEN,
            include=include if include else NOT_GIVEN,
            max_tool_calls=max_tool_calls if max_tool_calls is not None else NOT_GIVEN,
            reasoning=(
                {"effort": reasoning_effort}
                if self._is_gpt5_family(resolved_model) and reasoning_effort
                else NOT_GIVEN
            ),
        ) as stream:
            async for event in stream:
                if getattr(event, "type", None) == "response.output_text.delta":
                    delta = getattr(event, "delta", "")
                    if delta:
                        text_emitted = True
                        yield delta
            try:
                final_response = await stream.get_final_response()
            except RuntimeError:
                final_response = None

            # Fallback: reasoning models may not emit text delta events;
            # extract text from the final response if nothing was streamed.
            if not text_emitted and final_response is not None:
                fallback_text = self._to_response_result(final_response).text
                if fallback_text:
                    yield fallback_text

        if final_response is not None:
            result = self._to_response_result(final_response)
            self._usage = result.usage
            self._last_response = result
        else:
            self._usage = {}
