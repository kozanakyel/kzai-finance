"""PydanticAI models for Kirke's agents: Claude first, DeepSeek Flash when Claude cannot.

The Anthropic SDK retries a passing failure itself, then the same call goes to DeepSeek Flash,
the single fallback of every agent (``settings.fallback_model``). Roles:

    lead     Sonnet 5.5, effort from settings: decides, briefs, reads, edits
    desks    Haiku 5.5: the seven research desks
    writers  Haiku 5.5: one section each
    editor   Haiku 5.5: repetition, contradiction, unsupported numbers

``RunCost`` prices every model run and paid data call of a run with the table in ``pricing.py``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from anthropic import AsyncAnthropic  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings  # noqa: E402
from pydantic_ai.models.fallback import FallbackModel  # noqa: E402
from pydantic_ai.models.openai import OpenAIChatModel  # noqa: E402
from pydantic_ai.providers.anthropic import AnthropicProvider  # noqa: E402
from pydantic_ai.providers.deepseek import DeepSeekProvider  # noqa: E402
from pydantic_ai.providers.openai import OpenAIProvider  # noqa: E402

from app.config.settings import settings  # noqa: E402
from app.infra.llm.pricing import estimate_cost_usd  # noqa: E402

_MODELS: dict[str, Model] = {}


def build_model(model_key: str) -> Model:
    """The PydanticAI model for ``provider:model``, one shared instance per key. Every Claude
    model is wrapped so a failed call goes to the fallback model."""
    if model_key in _MODELS:
        return _MODELS[model_key]
    provider, name = model_key.split(":", 1)
    if provider == "anthropic":
        # The SDK's own spans are off: PydanticAI's span of each request already carries its tokens and
        # cost, and both together make Langfuse count every model call twice.
        sdk = AsyncAnthropic(api_key=settings.anthropic_api_key or None, open_telemetry=False)
        model: Model = AnthropicModel(name, provider=AnthropicProvider(anthropic_client=sdk))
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


def lead_settings(max_tokens: int = 16_000) -> AnthropicModelSettings:
    """The main agent: effort from settings, and its long instructions, tool list and growing
    transcript cached (other providers ignore the ``anthropic_`` keys)."""
    return AnthropicModelSettings(max_tokens=max_tokens, anthropic_effort=settings.lead_effort,  # type: ignore[typeddict-item]
                                  anthropic_cache_instructions="5m", anthropic_cache_tool_definitions="5m",
                                  anthropic_cache=True)


def haiku_settings(max_tokens: int = 16_000) -> AnthropicModelSettings:
    """A desk, a writer or the editor: instructions and transcript cached."""
    return AnthropicModelSettings(max_tokens=max_tokens, anthropic_cache_instructions="5m", anthropic_cache=True)


def answered_by(response: Any, fallback: str) -> str:
    """``provider:model`` of the model that wrote a response."""
    provider = (getattr(response, "provider_name", None) or "").lower()
    name = getattr(response, "model_name", None) or ""
    if not provider or not name:
        return fallback
    if "deepseek" in provider:
        provider = "deepseek"
    return f"{provider}:{name}"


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
    """What a run cost: every model run and every paid data call, added up."""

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
    def model_usd(self) -> float:
        return round(sum(r["cost_usd"] for r in self.runs), 6)

    @property
    def total_usd(self) -> float:
        return round(self.model_usd + sum(self.data_usd.values()), 6)

    def as_dict(self) -> dict[str, Any]:
        return {"runs": self.runs, "data_usd": self.data_usd, "model_usd": self.model_usd, "total_usd": self.total_usd}
