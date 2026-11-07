"""Real-data smoke test for AnthropicService: one tiny call per model (well under $0.001).

Skipped when no key is set (ANTHROPIC_API_KEY, or KZAI_ANTHROPIC_API_KEY in a cloud session).
Run with: pytest --run-cost tests/unit_tests/service_tests/ai_service_tests/test_anthropic_service_real.py
"""
from __future__ import annotations

import json

import pytest

from app.config.settings import settings
from app.infra.llm.anthropic_service import AnthropicService
from app.infra.llm.enums import ClaudeModelEnums


def _safe(text: str, n: int = 300) -> str:
    """Truncate and strip non-ASCII for Windows cp1252 terminal."""
    if len(text) > n:
        text = text[:n] + "..."
    return text.encode("ascii", errors="replace").decode("ascii")


@pytest.mark.parametrize("model", [ClaudeModelEnums.HAIKU_5_5, ClaudeModelEnums.SONNET_5_5])
async def test_json_answer_and_usage(model: str) -> None:
    if not settings.anthropic_api_key:
        pytest.skip("ANTHROPIC_API_KEY (or KZAI_ANTHROPIC_API_KEY) is required for real-data API tests.")
    svc = AnthropicService()
    raw = await svc.create_chat_completion(
        "Answer with one JSON object and nothing else.",
        json.dumps({"task": "Return {\"ok\": true, \"symbol\": \"BTCUSDT\"}."}, ensure_ascii=False),
        model=model, max_tokens=2000, reasoning_effort="low",
    )
    print(_safe(raw))
    assert json.loads(raw[raw.index("{"): raw.rindex("}") + 1])["ok"] is True
    usage = svc.get_last_usage()
    assert usage["input_tokens"] > 0 and usage["output_tokens"] > 0
