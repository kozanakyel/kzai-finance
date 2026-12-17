"""Respan client: every request carries disable_log, with fakes; one real call on a $0 model."""
from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any

import pytest

from app.config.settings import settings
from app.infra.llm.enums import RespanModelEnums
from app.infra.llm.respan_service import RESPAN_BASE_URL, RespanService


def _response(content: str = "ok", tool_calls: list[Any] | None = None) -> Any:
    message = SimpleNamespace(
        content=content, tool_calls=tool_calls,
        model_dump=lambda **_: {"role": "assistant", "content": content},
    )
    usage = SimpleNamespace(model_dump=lambda **_: {
        "prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14,
        "completion_tokens_details": {"reasoning_tokens": 2},
    })
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")], usage=usage)


class _FakeCompletions:
    def __init__(self, result: Any) -> None:
        self.result, self.calls = result, []

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return self.result


def _service(result: Any) -> tuple[RespanService, _FakeCompletions]:
    completions = _FakeCompletions(result)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return RespanService(client=client), completions  # type: ignore[arg-type]


@pytest.mark.free
def test_defaults_point_at_respan_and_a_free_model():
    service = RespanService()
    assert str(service.client.base_url) == RESPAN_BASE_URL + "/"
    assert service.default_model == RespanModelEnums.SUBQ_SAVANT_1_4


@pytest.mark.free
async def test_chat_completion_sends_disable_log_and_reads_usage():
    service, completions = _service(_response("hello"))
    text = await service.create_chat_completion("sys", "hi", max_tokens=50)
    assert text == "hello"
    sent = completions.calls[0]
    assert sent["extra_body"] == {"disable_log": True}
    assert sent["model"] == RespanModelEnums.SUBQ_SAVANT_1_4
    assert sent["messages"][0] == {"role": "system", "content": "sys"}
    assert service.last_usage["input_tokens"] == 10
    assert service.last_usage["reasoning_tokens"] == 2


@pytest.mark.free
async def test_tool_turn_sends_disable_log_and_parses_calls():
    call = SimpleNamespace(id="c1", function=SimpleNamespace(name="price", arguments='{"symbol": "TIA"}'))
    service, completions = _service(_response("", tool_calls=[call]))
    turn = await service.create_tool_turn([{"role": "user", "content": "x"}], tools=[{"type": "function"}])
    assert completions.calls[0]["extra_body"] == {"disable_log": True}
    assert turn.tool_calls == [{"id": "c1", "name": "price", "arguments": {"symbol": "TIA"}}]


@pytest.mark.free
async def test_disable_log_cannot_be_shared_and_mutated_between_calls():
    service, completions = _service(_response())
    await service.create_chat_completion("", "a")
    completions.calls[0]["extra_body"]["disable_log"] = False
    await service.create_chat_completion("", "b")
    assert completions.calls[1]["extra_body"] == {"disable_log": True}


@pytest.mark.network
async def test_real_call_on_a_free_model():
    if not (os.getenv("RESPAN_API_KEY", "").strip() or settings.respan_api_key.strip()):
        pytest.skip("RESPAN_API_KEY is required for the real Respan test.")
    service = RespanService(reasoning_effort="low")
    try:
        text = await service.create_chat_completion("", "Reply with the word READY only.", max_tokens=300)
    finally:
        await service.client.close()
    assert "READY" in text.upper()
