"""A person's model call through PydanticAI: one agent per call, tools the person holds,
Claude first and DeepSeek Flash when Claude cannot answer.

The agent loop is PydanticAI's: the model chooses its tools, reads their results and answers.
``LOOP_REQUESTS`` only stops a loop that never answers. The model is a ``FallbackModel``:
the Anthropic SDK retries a passing failure itself, then the same call goes to DeepSeek Flash
(``deepseek-flash`` through its OpenAI-compatible API). ``AgentAnswer.answered_model`` says
who answered, so a stored decision can be marked and priced as DeepSeek.
"""
from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai import Agent, Tool  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings  # noqa: E402
from pydantic_ai.models.fallback import FallbackModel  # noqa: E402
from pydantic_ai.models.openai import OpenAIChatModel  # noqa: E402
from pydantic_ai.providers.anthropic import AnthropicProvider  # noqa: E402
from pydantic_ai.providers.deepseek import DeepSeekProvider  # noqa: E402
from pydantic_ai.providers.openai import OpenAIProvider  # noqa: E402
from pydantic_ai.usage import UsageLimits  # noqa: E402

from app.config.settings import settings  # noqa: E402
from app.infra.llm.recorder import record_provider  # noqa: E402

DEEPSEEK_MODEL = "deepseek-flash"
LOOP_REQUESTS = 51          # stops only a loop that never answers (50 tool turns and the answer)

_MODELS: dict[str, Model] = {}


def persona_model(model_key: str) -> Model:
    """The PydanticAI model for ``provider:model``, one shared instance per key."""
    if model_key in _MODELS:
        return _MODELS[model_key]
    provider, name = model_key.split(":", 1)
    if provider == "anthropic":
        model: Model = AnthropicModel(name, provider=record_provider(AnthropicProvider(api_key=settings.anthropic_api_key or None)))
        if settings.deepseek_api_key:
            backup = OpenAIChatModel(DEEPSEEK_MODEL, provider=record_provider(DeepSeekProvider(api_key=settings.deepseek_api_key)))
            model = FallbackModel(model, backup)
    elif provider == "openai":
        model = OpenAIChatModel(name, provider=record_provider(OpenAIProvider(api_key=settings.openai_api_key or None)))
    elif provider == "deepseek":
        model = OpenAIChatModel(name, provider=record_provider(DeepSeekProvider(api_key=settings.deepseek_api_key or None)))
    else:
        raise ValueError(f"unknown persona model provider in {model_key!r}")
    _MODELS[model_key] = model
    return model


@dataclass
class AgentAnswer:
    text: str
    input_tokens: int
    output_tokens: int
    answered_model: str        # "provider:model" of the model that wrote the answer
    cache_read_tokens: int = 0  # the part of input_tokens read from Anthropic's prompt cache
    cache_write_tokens: int = 0 # the part of input_tokens written to it


def _answered(response: Any, fallback: str) -> str:
    provider = (getattr(response, "provider_name", None) or "").lower()
    name = getattr(response, "model_name", None) or ""
    if not provider or not name:
        return fallback
    if "deepseek" in provider:
        provider = "deepseek"
    return f"{provider}:{name}"


async def run_agent(
    model: Model,
    system_prompt: str,
    user_prompt: str,
    *,
    tools: Sequence[Tool] = (),
    max_tokens: int | None = None,
    effort: str | None = None,
    model_key: str = "",
) -> AgentAnswer:
    """One agent run: the model may call ``tools`` as often as it needs, then answers in text."""
    # Prompt caching (Anthropic only; other providers ignore these keys): the person's long system
    # prompt is cached for five minutes, and the transcript of a tool loop moves its breakpoint
    # forward, so a loop's later turns and the same person's next call read it at a tenth of the price.
    model_settings: dict[str, Any] = {"anthropic_cache_instructions": "5m", "anthropic_cache": True}
    if max_tokens:
        model_settings["max_tokens"] = max_tokens
    if effort:
        model_settings["anthropic_effort"] = effort
    agent = Agent(model, system_prompt=system_prompt, tools=list(tools), model_settings=AnthropicModelSettings(**model_settings))
    result = await agent.run(user_prompt, usage_limits=UsageLimits(request_limit=LOOP_REQUESTS))
    usage = result.usage
    return AgentAnswer(
        text=str(result.output or ""),
        input_tokens=int(usage.input_tokens or 0),
        output_tokens=int(usage.output_tokens or 0),
        answered_model=_answered(result.response, model_key),
        cache_read_tokens=int(getattr(usage, "cache_read_tokens", 0) or 0),
        cache_write_tokens=int(getattr(usage, "cache_write_tokens", 0) or 0),
    )


__all__ = ["DEEPSEEK_MODEL", "LOOP_REQUESTS", "AgentAnswer", "persona_model", "run_agent"]
