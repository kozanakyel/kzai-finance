"""Abstract interfaces for chat-completion capable LLM services."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any


class IChatCompletionModel(ABC):
    @abstractmethod
    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> str:
        raise NotImplementedError

    @abstractmethod
    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        raise NotImplementedError

