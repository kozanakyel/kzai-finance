"""PydanticAI models for the desk's agents: Claude first, DeepSeek Flash when Claude cannot.

Copied from KZAI's persona agent (app/infra/llm/persona_agent.py): the Anthropic SDK retries a
passing failure itself, then the same call goes to DeepSeek Flash, the single fallback of
every agent (``settings.fallback_model``). ``answered_by`` says who
wrote an answer, and ``RunCost`` prices every run of a report with the table in ``pricing.py``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai.models import Model  # noqa: E402
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings  # noqa: E402
from pydantic_ai.models.fallback import FallbackModel  # noqa: E402
from pydantic_ai.models.openai import OpenAIChatModel  # noqa: E402
from pydantic_ai.providers.anthropic import AnthropicProvider  # noqa: E402
from pydantic_ai.providers.deepseek import DeepSeekProvider  # noqa: E402
from pydantic_ai.providers.openai import OpenAIProvider  # noqa: E402

from desk.config.settings import settings  # noqa: E402
from desk.infra.llm.pricing import estimate_cost_usd  # noqa: E402

_MODELS: dict[str, Model] = {}


def build_model(model_key: str) -> Model:
    """The PydanticAI model for ``provider:model``, one shared instance per key."""
    if model_key in _MODELS:
        return _MODELS[model_key]
    provider, name = model_key.split(":", 1)
    if provider == "anthropic":
        model: Model = AnthropicModel(name, provider=AnthropicProvider(api_key=settings.anthropic_api_key or None))
        backup = fallback()
        if backup is not None:
            model = FallbackModel(model, backup)
    elif provider == "openai":
        model = OpenAIChatModel(name, provider=OpenAIProvider(api_key=settings.openai_api_key or None))
    elif provider == "deepseek":
        model = OpenAIChatModel(name, provider=DeepSeekProvider(api_key=settings.deepseek_api_key or None))
    else:
        raise ValueError(f"unknown model provider in {model_key!r}")
    _MODELS[model_key] = model
    return model


def fallback() -> Model | None:
    """The one model every Claude agent falls back to (``settings.fallback_model``)."""
    if not settings.fallback_model or not settings.deepseek_api_key:
        return None
    provider, name = settings.fallback_model.split(":", 1)
    if provider != "deepseek":
        raise ValueError(f"the fallback model must be a DeepSeek model, got {settings.fallback_model!r}")
    return OpenAIChatModel(name, provider=DeepSeekProvider(api_key=settings.deepseek_api_key))


def cached_settings(max_tokens: int | None = None) -> AnthropicModelSettings:
    """Anthropic prompt caching for the long instructions and the growing tool transcript
    (other providers ignore these keys)."""
    values: dict[str, Any] = {"anthropic_cache_instructions": "5m", "anthropic_cache": True}
    if max_tokens:
        values["max_tokens"] = max_tokens
    return AnthropicModelSettings(**values)


def answered_by(response: Any, fallback: str) -> str:
    """``provider:model`` of the model that wrote a response."""
    provider = (getattr(response, "provider_name", None) or "").lower()
    name = getattr(response, "model_name", None) or ""
    if not provider or not name:
        return fallback
    if "deepseek" in provider:
        provider = "deepseek"
    return f"{provider}:{name}"


def usage_of(result: Any) -> Any:
    """The run's usage (a property in PydanticAI 2)."""
    return result.usage


def run_totals(model_key: str, usage: Any, cost_usd: float) -> dict[str, Any]:
    """What one agent run used, for the trace: the model, its requests and tokens, our estimate."""
    return {"model": model_key, "requests": int(getattr(usage, "requests", 0) or 0),
            "tool_calls": int(getattr(usage, "tool_calls", 0) or 0),
            "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
            "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
            "cache_read_tokens": int(getattr(usage, "cache_read_tokens", 0) or 0),
            "cache_write_tokens": int(getattr(usage, "cache_write_tokens", 0) or 0),
            "estimated_cost_usd": cost_usd}


@dataclass
class RunCost:
    """What a report cost: every model run and every paid data call, added up."""

    runs: list[dict[str, Any]] = field(default_factory=list)
    data_usd: dict[str, float] = field(default_factory=dict)

    def add_run(self, agent: str, model_key: str, usage: Any) -> float:
        tokens_in = int(getattr(usage, "input_tokens", 0) or 0)
        tokens_out = int(getattr(usage, "output_tokens", 0) or 0)
        cache_read = int(getattr(usage, "cache_read_tokens", 0) or 0)
        cache_write = int(getattr(usage, "cache_write_tokens", 0) or 0)
        cost = estimate_cost_usd(model_key, tokens_in, tokens_out, cache_read, cache_write)
        self.runs.append({"agent": agent, "model": model_key, "requests": int(getattr(usage, "requests", 0) or 0),
                          "input_tokens": tokens_in, "output_tokens": tokens_out, "cache_read_tokens": cache_read,
                          "cache_write_tokens": cache_write, "cost_usd": cost})
        return cost

    def add_data(self, source: str, usd: float) -> None:
        self.data_usd[source] = round(self.data_usd.get(source, 0.0) + usd, 6)

    @property
    def total_usd(self) -> float:
        return round(sum(r["cost_usd"] for r in self.runs) + sum(self.data_usd.values()), 6)

    def as_dict(self) -> dict[str, Any]:
        return {"runs": self.runs, "data_usd": self.data_usd, "total_usd": self.total_usd}
