"""A scripted PydanticAI model for the persona service tests: answers in order, records what it saw.

Each reply is a text answer, an exception to raise, or ``("tool", name, args)`` for a tool call.
No network: this replaces the provider model through the services' ``model`` argument.
"""
from __future__ import annotations

from typing import Any

from pydantic_ai.messages import (
    ModelResponse,
    SystemPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel


class Scripted:
    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def _answer(self, messages, info: AgentInfo) -> ModelResponse:
        parts = [p for m in messages for p in getattr(m, "parts", [])]
        self.calls.append({
            "system_prompt": "\n".join(p.content for p in parts if isinstance(p, SystemPromptPart)),
            "user_prompt": next((p.content for p in parts if isinstance(p, UserPromptPart)), ""),
            "tools": [t.name for t in info.function_tools],
            "tool_returns": [p.content for p in parts if isinstance(p, ToolReturnPart)],
        })
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, tuple) and reply and reply[0] == "tool":
            return ModelResponse(parts=[ToolCallPart(reply[1], reply[2])])
        return ModelResponse(parts=[TextPart(str(reply))])

    @property
    def model(self) -> FunctionModel:
        return FunctionModel(self._answer)


__all__ = ["Scripted"]
