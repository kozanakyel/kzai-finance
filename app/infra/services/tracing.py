"""LangSmith helpers — one place for span shaping, usage reporting and the test guard.

The tree we want in LangSmith (one billable trace per symbol-day, not ~45 roots):

    daily_run BTCUSDT 2026-09-18          scripts/daily_run.py
    ├── prices                            PriceAgent
    ├── newspaper → daily_newspaper       chain → newspaper_agent → tavily/perplexity/… → newspaper_digest (llm)
    ├── sentiment → sentiment_agent → sentiment_llm_service (llm)
    └── crowd → crowd_day                 chain
        ├── population
        ├── persona CAUT-01 … WHALE-01    36 chains, each → persona_decision_service (llm)
        └── analyst_note → crowd_analyst_service (llm)

``@traceable`` attaches a child to whatever span is current, including across
``asyncio.gather`` (contextvars are copied into each task), so the tree falls out
of decorating the entry points; nothing here changes what the code computes.

Every ``llm`` span calls :func:`report_llm_usage` after the provider call so
LangSmith shows tokens per call and prices the models it knows (``ls_model_name``
+ ``usage_metadata`` is the documented contract). Free-tier tests run under
``tracing_context(enabled=False)`` (see ``tests/conftest.py``) so a bare
``pytest`` never writes junk traces into the production project.
"""
from __future__ import annotations

from typing import Any

from langsmith.run_helpers import get_current_run_tree, trace, traceable  # noqa: F401 - re-exported

__all__ = ["traceable", "trace", "get_current_run_tree", "drop_store", "provider_of", "report_llm_usage"]

_HIDDEN_ARGS = ("store", "newspaper_agent", "digest_service", "service")


def drop_store(inputs: dict[str, Any]) -> dict[str, Any]:
    """``process_inputs`` for chain spans: never serialise a DataStore or a client."""
    return {k: ("<injected>" if k in _HIDDEN_ARGS else v) for k, v in inputs.items()}


def provider_of(service: Any) -> str:
    """'OpenAIService' → 'openai'; falls back to the lower-cased class name. A service
    with a backup says who answered its last call."""
    current = getattr(service, "current_provider", None)
    if isinstance(current, str) and current:
        return current
    name = type(service).__name__.lower()
    for known in ("openai", "perplexity", "xai", "anthropic"):
        if known in name:
            return known
    return name.removesuffix("service") or name


def _usage_of(service: Any) -> dict[str, int]:
    getter = getattr(service, "get_last_usage", None)
    usage = getter() if callable(getter) else None
    if not usage:
        return {}
    tokens_in = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
    tokens_out = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
    if not tokens_in and not tokens_out:
        return {}
    total = int(usage.get("total_tokens") or (tokens_in + tokens_out))
    out: dict[str, Any] = {"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": total}
    reasoning = usage.get("reasoning_tokens")
    if reasoning:
        out["output_token_details"] = {"reasoning": int(reasoning)}
    return out


def report_llm_usage(service: Any, model: str) -> None:
    """Attach provider, model and token usage to the current LangSmith llm span.

    Safe to call anywhere: a no-op when tracing is off or no span is active.
    """
    run = get_current_run_tree()
    if run is None:
        return
    try:
        answered = getattr(service, "answered_model", None)
        if isinstance(answered, str) and answered:
            model = answered.split(":", 1)[1]
        run.add_metadata({"ls_provider": provider_of(service), "ls_model_name": model})
        usage = _usage_of(service)
        if usage:
            run.set(usage_metadata=usage)
    except Exception:  # noqa: BLE001 - telemetry must never break a call
        return
