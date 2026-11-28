"""Tracing: what goes to Langfuse and what stays out. Free: no network, no database."""
from __future__ import annotations

from types import SimpleNamespace

from langfuse._client.constants import LANGFUSE_TRACER_NAME

from app.infra import tracing


def _span(scope: str | None, failed: bool = False, **attributes):
    from opentelemetry.trace import Status, StatusCode

    return SimpleNamespace(instrumentation_scope=SimpleNamespace(name=scope) if scope else None, attributes=attributes,
                           status=Status(StatusCode.ERROR if failed else StatusCode.UNSET))


def test_the_anthropic_sdk_spans_are_not_exported_and_the_rest_are():
    # The Anthropic SDK's own span carries gen_ai.* attributes: Langfuse would keep it by default,
    # and PydanticAI's model request already carries the same call with its cost.
    assert tracing._export(_span("com.anthropic.sdk.python", **{"gen_ai.provider.name": "anthropic"})) is False
    # A failed call is kept: it has no cost, and it says why the backup model answered.
    assert tracing._export(_span("com.anthropic.sdk.python", failed=True, **{"error.type": "rate_limit_error"})) is True
    assert tracing._export(_span(LANGFUSE_TRACER_NAME)) is True
    assert tracing._export(_span("pydantic-ai")) is True
    assert tracing._export(_span("httpx")) is False
