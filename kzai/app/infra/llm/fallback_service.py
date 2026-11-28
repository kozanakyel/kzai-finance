"""Claude first, DeepSeek Flash when Claude cannot answer.

Every Claude config (Haiku and Sonnet) goes through this wrapper. A call that fails
for a passing reason (rate limit, overload, server error, timeout, lost connection)
is tried once more on Claude after a pause; if that fails too, the same call goes to
DeepSeek Flash through its OpenAI-compatible API. Any other failure (a refusal, an
empty answer, a bad request) is raised as it was: switching model would hide it.

``answered_model`` names who answered the last call, so a stored decision or note
can say it was not Claude. A tool loop that moved to DeepSeek stays there until the
next loop starts: Claude cannot resume a transcript whose last turns it did not write.
Web search has no backup (DeepSeek has no server-side search) and goes to Claude only.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import anthropic

from app.config.settings import settings
from app.infra.llm.anthropic_service import RAW_CONTENT_KEY, AnthropicService
from app.infra.llm.interfaces import IChatCompletionModel, ToolTurn
from app.shared.logger import get_logger

logger = get_logger("app.infra.llm.fallback")

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-flash"
BACKUP_PROVIDER = "deepseek"
RETRY_PAUSE_S = 20.0

PASSING_ERRORS: tuple[type[Exception], ...] = (
    anthropic.RateLimitError,        # 429
    anthropic.InternalServerError,   # 5xx, 529 overloaded
    anthropic.APITimeoutError,
    anthropic.APIConnectionError,
)


def _make_deepseek() -> IChatCompletionModel:
    from openai import AsyncOpenAI

    from app.infra.llm.openai_service import OpenAIService

    client = AsyncOpenAI(api_key=settings.deepseek_api_key, base_url=DEEPSEEK_BASE_URL)
    return OpenAIService(client=client, default_model=DEEPSEEK_MODEL)


def _openai_transcript(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop Claude's raw content blocks; what is left is plain OpenAI chat format."""
    return [{k: v for k, v in m.items() if k != RAW_CONTENT_KEY} for m in messages]


class ClaudeWithBackup(IChatCompletionModel):
    def __init__(
        self,
        primary: AnthropicService | None = None,
        backup: IChatCompletionModel | None = None,
        pause_s: float = RETRY_PAUSE_S,
    ) -> None:
        self.primary = primary or AnthropicService()
        self._backup = backup
        self.pause_s = pause_s
        self.answered_model: str | None = None   # "provider:model" of the last answer
        self._usage_from: IChatCompletionModel = self.primary
        self._loop_on_backup = False

    @property
    def backup(self) -> IChatCompletionModel:
        if self._backup is None:
            self._backup = _make_deepseek()
        return self._backup

    @property
    def current_provider(self) -> str:
        return (self.answered_model or "anthropic:").split(":", 1)[0]

    @property
    def answered_by_backup(self) -> bool:
        return self.current_provider == BACKUP_PROVIDER

    async def close(self) -> None:
        for service in (self.primary, self._backup):
            client = getattr(service, "client", None)
            closer = getattr(client, "close", None)
            if callable(closer):
                await closer()

    def get_last_usage(self) -> dict[str, Any] | None:
        return self._usage_from.get_last_usage()

    def _on_primary(self, model: str | None) -> None:
        self.answered_model = f"anthropic:{model or self.primary.default_model}"
        self._usage_from = self.primary

    def _on_backup(self) -> None:
        self.answered_model = f"{BACKUP_PROVIDER}:{DEEPSEEK_MODEL}"
        self._usage_from = self.backup

    async def _primary_twice(self, call, model: str | None):
        """Claude, and once more after a pause on a passing failure. Returns
        ``(result, None)`` or ``(None, last_error)`` when both tries failed that way."""
        try:
            return await call(), None
        except PASSING_ERRORS as exc:
            logger.warning({"message": "claude_retry", "model": model, "error": str(exc)[:200]})
        await asyncio.sleep(self.pause_s)
        try:
            return await call(), None
        except PASSING_ERRORS as exc:
            logger.warning({"message": "claude_to_deepseek", "model": model, "error": str(exc)[:200]})
            return None, exc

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
        async def claude():
            return await self.primary.create_chat_completion(
                system_prompt, user_prompt, model=model, max_tokens=max_tokens,
                response_format=response_format, temperature=temperature, reasoning_effort=reasoning_effort,
            )

        text, failed = await self._primary_twice(claude, model)
        if failed is None:
            self._on_primary(model)
            return text
        text = await self.backup.create_chat_completion(
            system_prompt, user_prompt, model=DEEPSEEK_MODEL, max_tokens=max_tokens,
            response_format=response_format, temperature=temperature,
        )
        self._on_backup()
        return text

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
        if not any(m.get("role") == "assistant" for m in messages):
            self._loop_on_backup = False   # a new loop starts on Claude
        if not self._loop_on_backup:
            async def claude():
                return await self.primary.create_tool_turn(
                    messages, tools, model=model, max_tokens=max_tokens, response_format=response_format,
                    temperature=temperature, reasoning_effort=reasoning_effort,
                )

            turn, failed = await self._primary_twice(claude, model)
            if failed is None:
                self._on_primary(model)
                return turn
            self._loop_on_backup = True
        turn = await self.backup.create_tool_turn(
            _openai_transcript(messages), tools, model=DEEPSEEK_MODEL, max_tokens=max_tokens,
            response_format=response_format, temperature=temperature,
        )
        self._on_backup()
        return turn

    async def create_web_search_response(self, *args: Any, **kwargs: Any):
        result = await self.primary.create_web_search_response(*args, **kwargs)
        self._on_primary(kwargs.get("model"))
        return result

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        async for line in self.primary.stream_chat_completion(
            system_prompt, user_prompt, model=model, max_tokens=max_tokens,
            response_format=response_format, temperature=temperature,
        ):
            yield line
        self._on_primary(model)
