"""Perplexity implementation using OpenAI-compatible chat completions API."""
from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI, NOT_GIVEN

from core.config.settings import settings
from core.llm.enums import PerplexityModelEnums
from core.llm.interfaces import IChatCompletionModel


class PerplexityService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        default_model: str = PerplexityModelEnums.SONAR,
    ):
        self.client = client or AsyncOpenAI(
            api_key=settings.perplexity_api_key,
            base_url="https://api.perplexity.ai",
        )
        self.default_model = default_model
        self._usage: dict[str, Any] | None = None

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
            "input_tokens": raw.get("input_tokens") or raw.get("prompt_tokens"),
            "output_tokens": raw.get("output_tokens") or raw.get("completion_tokens"),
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
        temperature: float = 0.2,
        search_recency_filter: str | None = None,
        search_domain_filter: list[str] | None = None,
    ) -> str:
        # Perplexity-only search controls travel in extra_body ("day" | "week" |
        # "month" | "year"; up to ~10 domains). Left None, the request is unchanged.
        extra: dict[str, Any] = {}
        if search_recency_filter:
            extra["search_recency_filter"] = search_recency_filter
        if search_domain_filter:
            extra["search_domain_filter"] = list(search_domain_filter)
        response = await self.client.chat.completions.create(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            response_format=response_format if response_format is not None else NOT_GIVEN,
            temperature=temperature,
            **({"extra_body": extra} if extra else {}),
        )
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        return (response.choices[0].message.content or "").strip()

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 4096,
        response_format: Any | None = None,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        stream = await self.client.chat.completions.create(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
            max_tokens=max_tokens,
            response_format=response_format if response_format is not None else NOT_GIVEN,
            temperature=temperature,
        )
        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if not content:
                continue
            for line in re.findall(r"[^\n]+|\n", content):
                yield line
