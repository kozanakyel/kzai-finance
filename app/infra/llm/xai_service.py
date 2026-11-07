"""xAI / Grok implementation using the OpenAI-compatible async client."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from openai import NOT_GIVEN, AsyncOpenAI
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.infra.llm.enums import XAIModelEnums
from app.infra.llm.interfaces import IChatCompletionModel


class XAICitation(BaseModel):
    url: str
    title: str = ""


class XAIToolCall(BaseModel):
    id: str | None = None
    type: str
    status: str | None = None
    call_id: str | None = None
    name: str | None = None
    arguments: str | None = None
    action: dict[str, Any] = Field(default_factory=dict)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class XAIResponseResult(BaseModel):
    text: str
    response_id: str | None = None
    model: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)
    citations: list[XAICitation] = Field(default_factory=list)
    tool_calls: list[XAIToolCall] = Field(default_factory=list)
    raw_response: Any = None

    model_config = {"arbitrary_types_allowed": True}


class XAIService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        default_model: str = settings.xai_model or XAIModelEnums.GROK_4_20_REASONING.value,
    ):
        self.client = client or AsyncOpenAI(
            api_key=settings.xai_api_key,
            base_url="https://api.x.ai/v1",
        )
        self.default_model = default_model
        self._usage: dict[str, Any] | None = None
        self._last_response: XAIResponseResult | None = None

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

        output_details = raw.get("output_tokens_details") or {}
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

    @staticmethod
    def _build_messages(system_prompt: str, user_prompt: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def get_last_usage(self) -> dict[str, Any] | None:
        return self._usage

    def get_last_response(self) -> XAIResponseResult | None:
        return self._last_response

    def _build_response_kwargs(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None,
        max_output_tokens: int,
        temperature: float,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = "auto",
        max_tool_calls: int | None = None,
        store: bool | None = None,
        previous_response_id: str | None = None,
    ) -> dict[str, Any]:
        return {
            "model": model or self.default_model,
            "input": self._build_messages(system_prompt, user_prompt),
            "max_output_tokens": max_output_tokens,
            "temperature": temperature,
            "tools": tools if tools else NOT_GIVEN,
            "tool_choice": tool_choice if tools and tool_choice is not None else NOT_GIVEN,
            "max_tool_calls": max_tool_calls if max_tool_calls is not None else NOT_GIVEN,
            "store": store if store is not None else NOT_GIVEN,
            "previous_response_id": (
                previous_response_id if previous_response_id is not None else NOT_GIVEN
            ),
        }

    async def _create_response_result(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 8192,
        temperature: float = 0.7,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = "auto",
        max_tool_calls: int | None = None,
        store: bool | None = None,
        previous_response_id: str | None = None,
    ) -> XAIResponseResult:
        response = await self.client.responses.create(
            **self._build_response_kwargs(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                max_output_tokens=max_output_tokens,
                temperature=temperature,
                tools=tools,
                tool_choice=tool_choice,
                max_tool_calls=max_tool_calls,
                store=store,
                previous_response_id=previous_response_id,
            )
        )

        result = self._to_response_result(response)
        self._usage = result.usage
        self._last_response = result
        return result

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> str:
        if response_format is not None:
            raise NotImplementedError(
                "xAI structured response_format handling is not implemented in this adapter yet."
            )

        result = await self._create_response_result(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=max_tokens,
            temperature=temperature,
        )
        return result.text

    async def create_function_calling_response(
        self,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict[str, Any]],
        model: str | None = None,
        max_output_tokens: int = 8192,
        temperature: float = 0.7,
        tool_choice: str | dict[str, Any] | None = "auto",
    ) -> XAIResponseResult:
        return await self._create_response_result(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
            tools=tools,
            tool_choice=tool_choice,
        )

    async def create_web_search_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 8192,
        max_tool_calls: int = 1,
    ) -> XAIResponseResult:
        return await self._create_response_result(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=max_output_tokens,
            tools=[{"type": "web_search"}],
            max_tool_calls=max_tool_calls,
        )

    async def create_x_search_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 8192,
        max_tool_calls: int = 1,
        allowed_x_handles: list[str] | None = None,
        excluded_x_handles: list[str] | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        enable_image_understanding: bool | None = None,
        enable_video_understanding: bool | None = None,
    ) -> XAIResponseResult:
        tool: dict[str, Any] = {"type": "x_search"}
        if allowed_x_handles is not None:
            tool["allowed_x_handles"] = allowed_x_handles
        if excluded_x_handles is not None:
            tool["excluded_x_handles"] = excluded_x_handles
        if from_date is not None:
            tool["from_date"] = from_date
        if to_date is not None:
            tool["to_date"] = to_date
        if enable_image_understanding is not None:
            tool["enable_image_understanding"] = enable_image_understanding
        if enable_video_understanding is not None:
            tool["enable_video_understanding"] = enable_video_understanding

        return await self._create_response_result(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=max_output_tokens,
            tools=[tool],
            max_tool_calls=max_tool_calls,
        )

    def _to_response_result(self, response: Any) -> XAIResponseResult:
        text = (getattr(response, "output_text", None) or "").strip()
        citations: list[XAICitation] = []
        tool_calls: list[XAIToolCall] = []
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
                        if getattr(annotation, "type", None) != "url_citation":
                            continue
                        citation = XAICitation(
                            url=getattr(annotation, "url", "") or "",
                            title=getattr(annotation, "title", "") or "",
                        )
                        if citation.url:
                            citations.append(citation)
                continue

            if not isinstance(item_type, str) or not item_type.endswith("_call"):
                continue

            tool_call_payload: dict[str, Any] = {
                "id": getattr(item, "id", None),
                "type": item_type,
                "status": getattr(item, "status", None),
            }
            for attr in ("call_id", "name", "arguments"):
                value = getattr(item, attr, None)
                if value is not None:
                    tool_call_payload[attr] = value
            action_payload = self._to_plain_dict(getattr(item, "action", None))
            if action_payload:
                tool_call_payload["action"] = action_payload
                sources = action_payload.get("sources")
                if isinstance(sources, list):
                    tool_call_payload["sources"] = sources
            tool_calls.append(XAIToolCall(**tool_call_payload))

        usage = self._normalize_usage(getattr(response, "usage", None))
        return XAIResponseResult(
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
        if response_format is not None:
            raise NotImplementedError(
                "xAI structured response_format streaming is not implemented in this adapter yet."
            )

        text_emitted = False
        final_response = None

        async with self.client.responses.stream(
            **self._build_response_kwargs(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                max_output_tokens=max_tokens,
                temperature=temperature,
            )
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
