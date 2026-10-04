"""Groq implementation of chat completion service interface."""
from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Any

from groq import AsyncGroq
from pydantic import BaseModel, Field

from core.config.settings import settings
from core.llm.enums import GroqModelEnums
from core.llm.interfaces import IChatCompletionModel, ToolTurn


class GroqCompoundResult(BaseModel):
    content: str
    reasoning: str | None = None
    executed_tools: list[dict] = Field(default_factory=list)
    """
    example output of the executed tools:
    "arguments": "{\"query\": \"PAXGUSDT news February 12, 2026\"}",
    "index": 0,
    "type": "search",
    "output": "Title: 2 Cryptocurrency Investments to Buy Hand Over Fist in February\nURL: https://finance.yahoo.com/news/2-cryptocurrency-investments-buy-hand-105300908.html\nContent: February 12, 2026 4 min read. In this article: 
    ==> i think we need to fecth urls with an extra llm or process then fetch the scraper then evaluate the news with this groqcompound process.
    """


class GroqService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncGroq | None = None,
        default_model: str = settings.groq_model or GroqModelEnums.GPT_OSS_120B,
    ):
        self.client = client or AsyncGroq(api_key=settings.groq_api_key)
        self.default_model = default_model
        self._usage: dict[str, Any] | None = None
        self._compound_client_instance: AsyncGroq | None = None

    @property
    def _compound_client(self) -> AsyncGroq:
        if self._compound_client_instance is None:
            self._compound_client_instance = AsyncGroq(
                api_key=settings.groq_api_key,
                default_headers={"Groq-Model-Version": "latest"},
            )
        return self._compound_client_instance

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
        return {
            "input_tokens": raw.get("prompt_tokens"),
            "output_tokens": raw.get("completion_tokens"),
            "total_tokens": raw.get("total_tokens"),
            "raw": raw,
        }

    def get_last_usage(self) -> dict[str, Any] | None:
        return self._usage

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 4096,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> str:
        kwargs: dict[str, Any] = dict(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_completion_tokens=max_tokens,
            temperature=temperature,
        )
        if response_format is not None:
            kwargs["response_format"] = response_format
        response = await self.client.chat.completions.create(**kwargs)
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        return (response.choices[0].message.content or "").strip()

    async def create_tool_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None = None,
        max_tokens: int = 4096,
        response_format: Any | None = None,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
    ) -> ToolTurn:
        """Plan 019 stage 4: one chat-completions turn with function tools over a transcript.
        Groq's JSON mode cannot be combined with tools on every model, so the response
        format is only sent when no tools are offered."""
        kwargs: dict[str, Any] = dict(
            model=model or self.default_model,
            messages=messages,
            max_completion_tokens=max_tokens,
            temperature=temperature,
        )
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        elif response_format is not None:
            kwargs["response_format"] = response_format
        response = await self.client.chat.completions.create(**kwargs)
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

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 4096,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        kwargs: dict[str, Any] = dict(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_completion_tokens=max_tokens,
            temperature=temperature,
            stream=True,
        )
        if response_format is not None:
            kwargs["response_format"] = response_format
        stream = await self.client.chat.completions.create(**kwargs)
        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if not content:
                continue
            for line in re.findall(r"[^\n]+|\n", content):
                yield line

    async def create_compound_completion(
        self,
        user_prompt: str,
        model: str = GroqModelEnums.COMPOUND,
        search_settings: dict[str, Any] | None = None,
    ) -> GroqCompoundResult:
        """Call a Groq Compound model with built-in web search and website visit.

        The Compound models autonomously decide when to search the web or visit
        a URL included in the prompt. Pass search_settings to filter domains or
        boost a country's results.
        """
        kwargs: dict[str, Any] = dict(
            model=model,
            messages=[{"role": "user", "content": user_prompt}],
        )
        if search_settings is not None:
            kwargs["search_settings"] = search_settings

        response = await self._compound_client.chat.completions.create(**kwargs)
        self._usage = self._normalize_usage(getattr(response, "usage", None))

        message = response.choices[0].message
        raw_tools = getattr(message, "executed_tools", None) or []

        tools: list[dict] = []
        for t in raw_tools:
            if hasattr(t, "model_dump"):
                tools.append(t.model_dump(exclude_none=True))
            elif isinstance(t, dict):
                tools.append(t)
            else:
                tools.append({"type": getattr(t, "type", None), "output": str(t)})

        return GroqCompoundResult(
            content=(message.content or "").strip(),
            reasoning=getattr(message, "reasoning", None),
            executed_tools=tools,
        )
