"""OpenAI implementation of chat completion service interface."""
from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI, NOT_GIVEN

from core.config.settings import settings
from core.llm.enums import OpenAIModelEnums
from core.llm.interfaces import IChatCompletionModel


class OpenAIService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        default_model: str = OpenAIModelEnums.GPT_4O_MINI,
    ):
        self.client = client or AsyncOpenAI(api_key=settings.openai_api_key)
        self.default_model = default_model
        self._usage: Any | None = None

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> str:
        response = await self.client.chat.completions.create(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            response_format=response_format if response_format is not None else NOT_GIVEN,
            temperature=temperature,
        )
        self._usage = response.usage
        return (response.choices[0].message.content or "").strip()

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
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

