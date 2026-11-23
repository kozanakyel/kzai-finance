"""Langfuse tracing helpers and the free-tier guard. Free: no network.

The free tier runs inside ``tracing_disabled``: no client is created and every helper is a
no-op. The decorator must leave a function's behaviour, return value and exceptions exactly
as they were, and the usage shaper must turn provider usage into Langfuse usage details.
"""
from __future__ import annotations

import pytest

from app.infra.services import tracing
from app.infra.services.tracing import (
    _usage_of,
    drop_store,
    get_current_run_tree,
    provider_of,
    report_llm_usage,
    trace,
    traceable,
)

pytestmark = pytest.mark.free


def test_free_tier_has_no_client_and_no_span():
    assert tracing._client() is None
    assert get_current_run_tree() is None


async def test_the_decorator_changes_nothing_when_tracing_is_off():
    @traceable(run_type="llm", name="x", tags=["t"], process_inputs=drop_store)
    async def add(a, b, store=None):
        return a + b

    @traceable
    def boom():
        raise ValueError("kept")

    assert await add(1, 2, store=object()) == 3
    with pytest.raises(ValueError, match="kept"):
        boom()
    async with trace("block", inputs={"a": 1}) as span:
        span.set(outputs={"ok": True})
        span.add_metadata({"k": 1})
        span.add_tags(["t"])


class _Svc:
    def __init__(self, usage):
        self._usage = usage

    def get_last_usage(self):
        return self._usage


class OpenAIService(_Svc):
    pass


class AnthropicService(_Svc):
    pass


def test_provider_of_reads_the_class_name():
    assert provider_of(OpenAIService({})) == "openai"
    assert provider_of(AnthropicService({})) == "anthropic"


def test_usage_accepts_both_token_vocabularies_and_the_cache():
    chat = _usage_of(_Svc({"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150}))
    responses = _usage_of(_Svc({"input_tokens": 120, "output_tokens": 30, "reasoning_tokens": 12,
                                "cache_read_tokens": 100, "cache_write_tokens": 5}))
    assert chat == {"input": 120, "output": 30, "total": 150}
    assert responses == {"input": 120, "output": 30, "total": 150, "cache_read": 100, "cache_write": 5, "reasoning": 12}
    assert _usage_of(_Svc(None)) == {} and _usage_of(_Svc({"prompt_tokens": 0})) == {}


def test_report_llm_usage_is_a_no_op_without_a_client():
    report_llm_usage(AnthropicService({"input_tokens": 1, "output_tokens": 1}), "claude-haiku-5-5")


def test_drop_store_hides_injected_objects():
    assert drop_store({"store": object(), "symbol": "BTCUSDT"})["store"] == "<injected>"


def _span(scope: str | None, failed: bool = False, **attributes):
    from types import SimpleNamespace

    from opentelemetry.trace import Status, StatusCode

    return SimpleNamespace(instrumentation_scope=SimpleNamespace(name=scope) if scope else None, attributes=attributes,
                           status=Status(StatusCode.ERROR if failed else StatusCode.UNSET))


def test_the_anthropic_sdk_spans_are_not_exported_and_ours_are():
    from langfuse._client.constants import LANGFUSE_TRACER_NAME

    # The Anthropic SDK's own span carries gen_ai.* attributes: Langfuse would keep it by default.
    assert tracing._export(_span("com.anthropic.sdk.python", **{"gen_ai.provider.name": "anthropic"})) is False
    # A failed call is kept: it has no cost, and it says why the backup model answered.
    assert tracing._export(_span("com.anthropic.sdk.python", failed=True, **{"error.type": "rate_limit_error"})) is True
    assert tracing._export(_span(LANGFUSE_TRACER_NAME)) is True
    assert tracing._export(_span("some.lib", **{"gen_ai.request.model": "x"})) is True
    assert tracing._export(_span("httpx")) is False


def test_the_environment_names_the_server(monkeypatch):
    monkeypatch.setenv("KZAI_ENV", "server")
    assert tracing._environment() == "server"
    monkeypatch.delenv("KZAI_ENV")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert tracing._environment() == "github-actions"
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert tracing._environment() == "local"
