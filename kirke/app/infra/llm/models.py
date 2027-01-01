"""PydanticAI models for Kirke's agents: one table of roles, Claude first, DeepSeek Flash when Claude cannot.

``config/models.yaml`` says which model each role runs on (lead, desk, writer, editor, guard, chat)
and with which settings; every agent in ``agents/*/agent.yaml`` names its role. The Anthropic SDK
retries a passing failure itself, then the same call goes to the fallback model (DeepSeek Flash).

``RunCost`` prices every model run and paid data call of a run with the table in ``pricing.py``.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

import yaml  # noqa: E402
from anthropic import AsyncAnthropic  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings  # noqa: E402
from pydantic_ai.models.fallback import FallbackModel  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings  # noqa: E402
from pydantic_ai.providers.anthropic import AnthropicProvider  # noqa: E402
from pydantic_ai.providers.deepseek import DeepSeekProvider  # noqa: E402
from pydantic_ai.providers.openai import OpenAIProvider  # noqa: E402

from app.config.settings import REPO_ROOT, settings  # noqa: E402
from app.infra.llm.pricing import estimate_cost_usd  # noqa: E402

OPENROUTER = "https://openrouter.ai/api/v1"
RESPAN = "https://api.respan.ai/api"
# Respan keeps a log row of every call; this header drops the prompt and the answer from it (the row with model,
# tokens and cost stays). Checked 2026-12-17.
RESPAN_NO_LOG = {"X-Data-Respan-Params": json.dumps({"disable_log": True})}

_MODELS: dict[str, Model] = {}


MIN_OUTPUT_TOKENS = 16_000


@dataclass(frozen=True)
class Role:
    """One role of ``config/models.yaml``: its model and settings."""

    name: str
    model: str                                  # provider:model
    max_tokens: int | None = None
    effort: str | None = None
    cache_instructions: str | None = None
    cache_tool_definitions: str | None = None
    cache_messages: bool = False

    def settings(self) -> AnthropicModelSettings | None:
        """The role's model settings; providers other than Anthropic ignore the ``anthropic_`` keys."""
        # Never under MIN_OUTPUT_TOKENS: a long answer or a big tool call must not be cut (Ugur, 2026-12-19).
        out: dict[str, Any] = {"max_tokens": max(self.max_tokens or 0, MIN_OUTPUT_TOKENS)}
        if self.effort:
            out["anthropic_effort"] = self.effort
        if self.name in {"letter", "sceptic"} and self.model == "anthropic:claude-sonnet-5-6":
            # A structured-output retry can change the tool prefix. Let Anthropic
            # discard incompatible thinking blocks while preserving the dialogue.
            out["anthropic_thinking"] = {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}
        if self.cache_instructions:
            out["anthropic_cache_instructions"] = self.cache_instructions
        if self.cache_tool_definitions:
            out["anthropic_cache_tool_definitions"] = self.cache_tool_definitions
        if self.cache_messages:
            out["anthropic_cache"] = True
        return AnthropicModelSettings(**out)  # type: ignore[typeddict-item]


@lru_cache
def model_table() -> dict[str, Any]:
    """``config/models.yaml``, read once."""
    return yaml.safe_load((REPO_ROOT / "config" / "models.yaml").read_text(encoding="utf-8")) or {}


def role(name: str) -> Role:
    rows = model_table().get("roles") or {}
    if name not in rows:
        raise KeyError(f"config/models.yaml has no role {name!r}; roles: {', '.join(rows)}")
    return Role(name=name, **rows[name])


def role_names() -> list[str]:
    return list((model_table().get("roles") or {}).keys())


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
    elif provider == "openrouter":
        # TypeSafe's typed decision models (Jev) through OpenRouter: a pick per field with its probability.
        from pydantic_ai.models.system_one import SystemOneModel
        from pydantic_ai.providers.system_one import SystemOneProvider

        from app.shared.errors import MissingKeyError

        if not settings.open_router_api_key:
            raise MissingKeyError("OPEN_ROUTER_API_KEY")
        model = SystemOneModel(name, provider=SystemOneProvider(base_url=OPENROUTER, api_key=settings.open_router_api_key))
    elif provider == "openrouter-free":
        # OpenRouter's chat API, for the after-budget chain's free models.
        model = OpenAIChatModel(name, provider=OpenAIProvider(openai_client=_chain_client(OPENROUTER, _key("OPEN_ROUTER_API_KEY", settings.open_router_api_key))))
    elif provider == "openrouter-paid":
        # OpenRouter's paid chat API: the after-budget chain's second home for each model.
        provider_ = OpenAIProvider(openai_client=_chain_client(OPENROUTER, _key("OPEN_ROUTER_API_KEY", settings.open_router_api_key)))
        profile = {**(provider_.model_profile(name) or {}), "supports_forced_tool_choice": False}
        model = OpenAIChatModel(name, provider=provider_, profile=profile)
    elif provider == "respan":
        client = _chain_client(RESPAN, _key("RESPAN_API_KEY", settings.respan_api_key), headers=RESPAN_NO_LOG)
        # SubQ Savant reasons at length by default; low effort keeps a chat answer to seconds (tested 2026-12-17).
        extra = OpenAIChatModelSettings(openai_reasoning_effort="low") if "savant" in name else None
        # Respan's gateway refuses tool_choice "required" for some models (Muse Ember, tested 2026-12-19), which
        # structured output (desks, sub-agents) asks for; without it pydantic-ai lets the model pick the output tool.
        provider_ = OpenAIProvider(openai_client=client)
        profile = {**(provider_.model_profile(name) or {}), "supports_forced_tool_choice": False}
        model = OpenAIChatModel(name, provider=provider_, settings=extra, profile=profile)
    elif provider == "chain":
        from app.infra.llm.chain import build_chain

        keys = (model_table().get("chains") or {}).get(name)
        if not keys:
            raise ValueError(f"config/models.yaml has no chain {name!r}")
        model = build_chain(name, [(k, _chain_member(k)) for k in keys if _has_key(k)])
    else:
        raise ValueError(f"unknown model provider in {model_key!r}")
    _MODELS[model_key] = model
    return model


def _key(name: str, value: str) -> str:
    from app.shared.errors import MissingKeyError

    if not value:
        raise MissingKeyError(name)
    return value


def _chain_client(base_url: str, api_key: str, *, headers: dict[str, str] | None = None) -> AsyncOpenAI:
    """No retries of its own and a short timeout: in a chain the next model is the retry."""
    return AsyncOpenAI(base_url=base_url, api_key=api_key, default_headers=headers, max_retries=0,
                       timeout=settings.chain_timeout_s)


def _has_key(model_key: str) -> bool:
    provider = model_key.split(":", 1)[0]
    return bool({"openrouter-free": settings.open_router_api_key, "openrouter-paid": settings.open_router_api_key,
                 "respan": settings.respan_api_key,
                 "deepseek": settings.deepseek_api_key, "anthropic": settings.anthropic_api_key}.get(provider, True))


def _chain_member(model_key: str) -> Model:
    """A chain's model: DeepSeek without the SDK's own retries (the chain moves on instead), others as built."""
    provider, name = model_key.split(":", 1)
    if provider == "deepseek":
        client = _chain_client("https://api.deepseek.com", settings.deepseek_api_key)
        return OpenAIChatModel(name, provider=DeepSeekProvider(openai_client=client))
    return build_model(model_key)


def fallback() -> Model | None:
    """The one model every Claude agent falls back to (``fallback`` in config/models.yaml)."""
    key = model_table().get("fallback") or ""
    if not key:
        return None
    provider, name = key.split(":", 1)
    if provider == "chain":         # DeepSeek, then Respan's models: built only from the members with a key
        keys = [k for k in (model_table().get("chains") or {}).get(name) or [] if _has_key(k)]
        if not keys:
            return None
        from app.infra.llm.chain import build_chain

        return build_chain(name, [(k, _chain_member(k)) for k in keys])
    if provider != "deepseek":
        raise ValueError(f"the fallback must be a DeepSeek model or a chain, got {key!r}")
    if not settings.deepseek_api_key:
        return None
    return OpenAIChatModel(name, provider=DeepSeekProvider(api_key=settings.deepseek_api_key))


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


def _fell_back(model_key: str, messages: list[Any]) -> bool:
    """True when a response came from another model than ``model_key`` (a Claude call that went to its fallback)."""
    from pydantic_ai.messages import ModelResponse

    from app.infra.llm.pricing import price_key

    return any(isinstance(m, ModelResponse) and m.model_name and price_key(m.model_name) not in (None, model_key)
               for m in messages)


@dataclass
class RunCost:
    """What a run cost: every model run and every paid data call, added up."""

    runs: list[dict[str, Any]] = field(default_factory=list)
    data_usd: dict[str, float] = field(default_factory=dict)

    def add_run(self, agent: str, model_key: str, usage: Any, messages: list[Any] | None = None) -> float:
        """Price one agent run. A chain's run is priced response by response, at the model that answered each."""
        if messages is not None and (model_key.startswith("chain:") or _fell_back(model_key, messages)):
            return self._add_chain_run(agent, model_key, usage, messages)
        tokens_in = int(getattr(usage, "input_tokens", 0) or 0)
        tokens_out = int(getattr(usage, "output_tokens", 0) or 0)
        cache_read = int(getattr(usage, "cache_read_tokens", 0) or 0)
        cache_write = int(getattr(usage, "cache_write_tokens", 0) or 0)
        cost = estimate_cost_usd(model_key, tokens_in, tokens_out, cache_read, cache_write)
        self.runs.append({"agent": agent, "model": model_key, "requests": int(getattr(usage, "requests", 0) or 0),
                          "input_tokens": tokens_in, "output_tokens": tokens_out, "cache_read_tokens": cache_read,
                          "cache_write_tokens": cache_write, "cost_usd": cost})
        return cost

    def _add_chain_run(self, agent: str, model_key: str, usage: Any, messages: list[Any]) -> float:
        from pydantic_ai.messages import ModelResponse

        from app.infra.llm.pricing import price_key

        cost, answered = 0.0, []
        for m in messages:
            if not isinstance(m, ModelResponse):
                continue
            key = price_key(m.model_name)
            if m.model_name and m.model_name not in answered:
                answered.append(m.model_name)
            if key:
                u = m.usage
                cost += estimate_cost_usd(key, u.input_tokens, u.output_tokens, u.cache_read_tokens, u.cache_write_tokens)
        cost = round(cost, 6)
        self.runs.append({"agent": agent, "model": model_key, "answered_by": answered,
                          "requests": int(getattr(usage, "requests", 0) or 0),
                          "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
                          "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
                          "cache_read_tokens": 0, "cache_write_tokens": 0, "cost_usd": cost})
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
