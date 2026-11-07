"""LangSmith tracing helpers and the free-tier guard. Free: no network.

Two things are pinned here. First, a free-tier test runs with tracing disabled
at the contextvar level, so ``load_dotenv(override=True)`` calls elsewhere
cannot switch it back on mid-session. Second, the usage reporter is a no-op
without a span and shapes provider usage into LangSmith's ``usage_metadata``.
"""
from __future__ import annotations

import pytest
from langsmith import utils as ls_utils
from langsmith.run_helpers import get_current_run_tree

from app.infra.services.tracing import (
    _usage_of,
    drop_store,
    provider_of,
    report_llm_usage,
)

pytestmark = pytest.mark.free


def test_free_tier_runs_with_tracing_disabled_sync():
    assert ls_utils.tracing_is_enabled() is False


async def test_free_tier_runs_with_tracing_disabled_async():
    assert ls_utils.tracing_is_enabled() is False
    assert get_current_run_tree() is None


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


def test_usage_accepts_both_token_vocabularies():
    chat = _usage_of(_Svc({"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150}))
    responses = _usage_of(_Svc({"input_tokens": 120, "output_tokens": 30, "reasoning_tokens": 12}))
    assert chat == {"input_tokens": 120, "output_tokens": 30, "total_tokens": 150}
    assert responses["total_tokens"] == 150 and responses["output_token_details"] == {"reasoning": 12}
    assert _usage_of(_Svc(None)) == {} and _usage_of(_Svc({"prompt_tokens": 0})) == {}


def test_report_llm_usage_is_a_no_op_without_a_span():
    report_llm_usage(OpenAIService({"prompt_tokens": 1, "completion_tokens": 1}), "gpt-5-mini")


def test_drop_store_hides_injected_objects_only():
    out = drop_store({"symbol": "BTCUSDT", "store": object(), "service": object(), "day": "2026-09-18"})
    assert out == {"symbol": "BTCUSDT", "store": "<injected>", "service": "<injected>", "day": "2026-09-18"}
