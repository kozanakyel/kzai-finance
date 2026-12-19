"""Model chains: a row of models tried in order, the first that answers wins (``chains`` in config/models.yaml).

Kirke Studio runs every agent on the ``after-budget`` chain once the month's budget is spent: three free models on
OpenRouter, SubQ Savant on Respan (free, its own quota), then the cheapest paid ones (Muse Ember and DeepSeek V4.1
Flash on Respan, DeepSeek Flash direct).

    ChainMember   one model of a chain. It is skipped at once, before any call, while it rests after a failure
                  (a 429, a 5xx, a timeout or a broken tool call) and, for an OpenRouter free model, when the
                  account's free requests of the day are nearly used up. Every free request is counted.
    build_chain   the FallbackModel over the members: any ModelAPIError moves to the next model.
    free_used     today's count of OpenRouter free requests (llm_counters, one row a day).

A member stamps its own name on every response it writes, so the UI, Langfuse and the cost table see which model
answered (``z-ai/glm-5.3:free``), not the chain. A broken tool call (an unknown tool, arguments that are not JSON)
fails over at once when the request is not streamed; in a streamed request the answer has already reached the
owner, so the member rests and the next request starts further down the chain.
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date
from typing import Any

from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models import Model, ModelRequestParameters, StreamedResponse
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

from app.config.settings import settings
from app.shared.clock import utcnow

log = logging.getLogger(__name__)

FREE_KEY = "openrouter-free"        # the llm_counters key, and the provider prefix that counts against it


@dataclass
class _Today:
    day: date | None = None
    count: int = 0
    loaded: bool = False


_today = _Today()
_resting: dict[str, float] = {}     # member key -> monotonic time it may be tried again


async def free_used() -> int:
    """OpenRouter free requests made today (UTC), from the database once a day, then kept here."""
    day = utcnow().date()
    if _today.day != day or not _today.loaded:
        _today.day, _today.count, _today.loaded = day, 0, True
        try:
            from app.infra.db.models import LlmCounter
            from app.infra.db.session import session

            async with session() as db:
                row = await db.get(LlmCounter, (day, FREE_KEY))
                _today.count = row.count if row else 0
        except Exception as exc:  # noqa: BLE001 - no database: count from zero in this process
            log.warning("llm_counters unreadable: %s", exc)
    return _today.count


async def _count_free(*, set_to: int | None = None) -> None:
    """One more free request today, or the day's count set outright (``set_to``, after a 402)."""
    await free_used()
    _today.count = set_to if set_to is not None else _today.count + 1
    try:
        from sqlalchemy.dialects.postgresql import insert

        from app.infra.db.models import LlmCounter
        from app.infra.db.session import session

        stmt = insert(LlmCounter).values(day=_today.day, key=FREE_KEY, count=_today.count)
        stmt = stmt.on_conflict_do_update(index_elements=["day", "key"],
                                          set_={"count": stmt.excluded.count if set_to is not None else LlmCounter.count + 1})
        async with session() as db:
            await db.execute(stmt)
    except Exception as exc:  # noqa: BLE001 - the count in this process still holds
        log.warning("llm_counters not written: %s", exc)


def rest(key: str, seconds: float | None = None) -> None:
    _resting[key] = time.monotonic() + (settings.chain_rest_s if seconds is None else seconds)


def resting(key: str) -> bool:
    return _resting.get(key, 0.0) > time.monotonic()


def reset() -> None:
    """Forget rests and the cached count (tests)."""
    _resting.clear()
    _today.day, _today.count, _today.loaded = None, 0, False


def broken_tool_call(response: ModelResponse, params: ModelRequestParameters) -> str | None:
    """Why a response's tool call cannot run (an unknown tool, arguments that are not a JSON object), or None."""
    known = params.tool_defs
    for part in response.parts:
        if not isinstance(part, ToolCallPart):
            continue
        if part.tool_name not in known:
            return f"called an unknown tool {part.tool_name!r}"
        if isinstance(part.args, str) and part.args.strip():
            try:
                if not isinstance(json.loads(part.args), dict):
                    return f"arguments of {part.tool_name} are not a JSON object"
            except ValueError:
                return f"arguments of {part.tool_name} are not JSON"
    return None


class ChainMember(WrapperModel):
    """One model of a chain: skipped while it rests or past the free limit, and named on its responses."""

    def __init__(self, wrapped: Model, key: str):
        super().__init__(wrapped)
        self.key = key
        self.name = key.split(":", 1)[1]
        self.free = key.startswith(f"{FREE_KEY}:")

    @property
    def model_name(self) -> str:
        return self.name

    async def _check(self) -> None:
        if resting(self.key):
            raise ModelAPIError(self.name, "skipped: resting after a failure")
        if self.free and await free_used() >= settings.openrouter_free_skip_at:
            raise ModelAPIError(self.name, "skipped: OpenRouter's free requests for today are nearly used up")
        if self.free:
            await _count_free()

    async def _failed(self, exc: Exception) -> None:
        if isinstance(exc, ModelHTTPError) and exc.status_code == 402 and self.free:
            # A negative OpenRouter balance: every free model answers 402 too, so none is tried again today.
            await _count_free(set_to=settings.openrouter_free_per_day)
        # A 429 from a free model is usually its upstream provider being full (glm-5.3 answered 429 every time in the
        # live test), not our own rate: it rests ten times longer than other failures.
        rest(self.key, settings.chain_rest_s * 10 if isinstance(exc, ModelHTTPError) and exc.status_code == 429 else None)

    def _stamp(self, response: ModelResponse) -> ModelResponse:
        response.model_name = self.name
        return response

    async def request(self, messages: list[ModelMessage], model_settings: ModelSettings | None,
                      model_request_parameters: ModelRequestParameters) -> ModelResponse:
        await self._check()
        try:
            response = await self.wrapped.request(messages, model_settings, model_request_parameters)
        except ModelAPIError as exc:
            await self._failed(exc)
            raise
        why = broken_tool_call(response, model_request_parameters)
        if why:
            rest(self.key)
            raise ModelAPIError(self.name, f"broken tool call: {why}")
        return self._stamp(response)

    @asynccontextmanager
    async def request_stream(self, messages: list[ModelMessage], model_settings: ModelSettings | None,
                             model_request_parameters: ModelRequestParameters,
                             run_context: Any = None) -> AsyncGenerator[StreamedResponse]:
        await self._check()
        try:
            async with self.wrapped.request_stream(messages, model_settings, model_request_parameters, run_context) as stream:
                if hasattr(stream, "_model_name"):
                    stream._model_name = self.name  # type: ignore[attr-defined] # the response carries the member's name
                yield stream
                if broken_tool_call(stream.get(), model_request_parameters):
                    rest(self.key)          # already streamed: the next request starts further down the chain
        except ModelAPIError as exc:
            await self._failed(exc)
            raise


def build_chain(name: str, members: list[tuple[str, Model]]) -> Model:
    """The chain ``name`` over ``(key, model)`` pairs, in order."""
    if not members:
        raise ValueError(f"chain {name!r} has no model with a key set")
    wrapped = [ChainMember(model, key) for key, model in members]
    return FallbackModel(*wrapped, fallback_on=(ModelAPIError,))
