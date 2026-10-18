"""Abstract interfaces for chat-completion capable LLM services."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field


@dataclass
class ToolTurn:
    """One model turn in a tool loop (plan 019 stage 4): the text it wrote, the tool calls
    it asked for (``[{"id", "name", "arguments": dict}]``) and why it stopped."""

    content: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    finish_reason: str = "stop"
    assistant_message: dict[str, Any] | None = None   # the raw assistant message, to append to the transcript


class WebSearchResult(BaseModel):
    """A model's answer written from its own web searches: the text, the sources it cited
    (``[{"url", "title"}]``, first citation of each URL) and how many searches it ran."""

    text: str
    citations: list[dict[str, str]] = Field(default_factory=list)
    n_searches: int = 0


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
        """One turn of a tool loop over a full message transcript (plan 019 stage 4).

        ``messages`` holds system, user, assistant (with tool_calls) and tool-result
        messages in OpenAI chat format; ``tools`` are function schemas. Adapters that can
        call tools override this; the default says so instead of pretending.
        """
        raise NotImplementedError(f"{type(self).__name__} cannot call tools")
