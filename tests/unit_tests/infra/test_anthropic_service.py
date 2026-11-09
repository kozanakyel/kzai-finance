"""AnthropicService: request shape and transcript translation — free tier, fake client."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.infra.llm.anthropic_service import RAW_CONTENT_KEY, AnthropicService
from app.shared.errors import ExternalAPIError


def _block(type_: str, **fields: Any) -> SimpleNamespace:
    return SimpleNamespace(type=type_, **fields)


def _response(content: list, stop_reason: str = "end_turn", **usage: int) -> SimpleNamespace:
    counts = {"input_tokens": 100, "output_tokens": 20, **usage}
    return SimpleNamespace(content=content, stop_reason=stop_reason, stop_details=None,
                           usage=SimpleNamespace(model_dump=lambda exclude_none=True: dict(counts)))


class _FakeMessages:
    def __init__(self, replies: list) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any):
        self.calls.append(kwargs)
        return self.replies.pop(0)


def _service(*replies) -> tuple[AnthropicService, _FakeMessages]:
    messages = _FakeMessages(list(replies))
    return AnthropicService(client=SimpleNamespace(messages=messages)), messages


async def test_chat_completion_reads_text_blocks_and_maps_effort() -> None:
    svc, fake = _service(_response(
        [_block("thinking", thinking="", signature="sig"), _block("text", text=' {"a": 1} ')],
        cache_read_input_tokens=900,
    ))
    out = await svc.create_chat_completion("sys", "user", model="claude-haiku-5-5", max_tokens=8000,
                                           response_format={"type": "json_object"}, reasoning_effort="minimal")
    assert out == '{"a": 1}'
    call = fake.calls[0]
    assert call["system"] == "sys" and call["max_tokens"] == 8000
    assert call["output_config"] == {"effort": "low"}
    assert "temperature" not in call and "response_format" not in call
    assert svc.get_last_usage()["input_tokens"] == 1000      # cache reads count as input


async def test_empty_answer_names_the_stop_reason() -> None:
    svc, _ = _service(_response([_block("thinking", thinking="", signature="s")], stop_reason="max_tokens"))
    with pytest.raises(ExternalAPIError, match="max_tokens"):
        await svc.create_chat_completion("sys", "user")


async def test_refusal_raises() -> None:
    svc, _ = _service(_response([], stop_reason="refusal"))
    with pytest.raises(ExternalAPIError, match="declined"):
        await svc.create_chat_completion("sys", "user")


async def test_tool_loop_round_trip_keeps_raw_blocks_and_declares_tools() -> None:
    tool_use = _block("tool_use", id="tu_1", name="price_history", input={"days": 7})
    first = _response([_block("thinking", thinking="", signature="sig"), tool_use], stop_reason="tool_use")
    final = _response([_block("text", text='{"action": "HOLD"}')])
    svc, fake = _service(first, final)
    schemas = [{"type": "function", "function": {"name": "price_history", "description": "closes",
                                                  "parameters": {"type": "object", "properties": {"days": {"type": "integer"}}}}}]
    transcript: list[dict] = [{"role": "system", "content": "stack"}, {"role": "user", "content": "{}"}]

    turn = await svc.create_tool_turn(transcript, schemas, model="claude-haiku-5-5", reasoning_effort="low")
    assert turn.tool_calls == [{"id": "tu_1", "name": "price_history", "arguments": {"days": 7}}]
    assert turn.finish_reason == "tool_calls"
    assert fake.calls[0]["system"] == "stack"
    assert fake.calls[0]["tools"][0]["input_schema"]["properties"]["days"]["type"] == "integer"
    assert fake.calls[0]["tool_choice"] == {"type": "auto"}

    transcript.append(turn.assistant_message)
    transcript.append({"role": "tool", "tool_call_id": "tu_1", "content": "[1, 2]"})
    answer = await svc.create_tool_turn(transcript, [], model="claude-haiku-5-5")
    assert answer.content == '{"action": "HOLD"}' and answer.tool_calls == []
    second = fake.calls[1]
    assert second["tool_choice"] == {"type": "none"} and second["tools"] == fake.calls[0]["tools"]
    assistant, results = second["messages"][1], second["messages"][2]
    assert assistant["content"] is turn.assistant_message[RAW_CONTENT_KEY]     # thinking block travels back
    assert results == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tu_1", "content": "[1, 2]"}]}


def test_openai_shaped_assistant_message_converts() -> None:
    _, messages = AnthropicService._transcript_to_anthropic([
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "a", "arguments": '{"x": 1}'}},
            {"id": "c2", "type": "function", "function": {"name": "b", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "r1"},
        {"role": "tool", "tool_call_id": "c2", "content": "r2"},
    ])
    assert messages[1]["content"][0] == {"type": "tool_use", "id": "c1", "name": "a", "input": {"x": 1}}
    assert [b["tool_use_id"] for b in messages[2]["content"]] == ["c1", "c2"]   # one user turn


def test_persona_and_analyst_configs_route_to_claude() -> None:
    from app.config.ai_settings import AI_SETTINGS
    from app.config.pricing import estimate_cost_usd

    persona = AI_SETTINGS.persona_config("anthropic:claude-haiku-5-5")
    assert isinstance(persona.service.primary, AnthropicService)
    assert persona.model == "claude-haiku-5-5" and persona.reasoning_effort == "low"
    assert persona.response_format is None
    assert persona.max_tokens == 2 * AI_SETTINGS.PERSONA_CALL_MAX_TOKENS

    # Production's analyst is Sonnet 5.5 at medium effort since 2026-10-08.
    production = AI_SETTINGS.CROWD_ANALYST_CONFIG
    assert isinstance(production.service.primary, AnthropicService) and production.model == "claude-sonnet-5-5"
    assert production.reasoning_effort == "medium"
    # A trial can still put the analyst back on an OpenAI model, JSON mode included.
    other = AI_SETTINGS.analyst_config("openai:gpt-5-mini")
    assert other.model == "gpt-5-mini" and other.response_format == {"type": "json_object"}
    assert other.system_prompt == production.system_prompt
    with pytest.raises(ValueError):
        AI_SETTINGS.persona_config("groq:openai/gpt-oss-20b")      # removed 2026-10-08

    assert estimate_cost_usd("anthropic:claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)


# ── web search (the newspaper fallback since 2026-10-18) ─────────────────────

def _search_response(content: list, stop_reason: str = "end_turn", searches: int = 0) -> SimpleNamespace:
    counts = {"input_tokens": 1000, "output_tokens": 200}
    return SimpleNamespace(content=content, stop_reason=stop_reason, stop_details=None,
                           usage=SimpleNamespace(model_dump=lambda exclude_none=True: dict(counts),
                                                 server_tool_use=SimpleNamespace(web_search_requests=searches)))


def _cite(url: str, title: str) -> SimpleNamespace:
    return SimpleNamespace(url=url, title=title, cited_text="...")


async def test_web_search_resumes_a_paused_turn_and_collects_unique_citations() -> None:
    first = _search_response([_block("server_tool_use", id="s1", name="web_search", input={"query": "q"}),
                              _block("text", text="ETF flows were negative. ", citations=[_cite("https://a.example/1", "A")])],
                             stop_reason="pause_turn", searches=2)
    second = _search_response([_block("text", text="Funding turned negative.",
                                      citations=[_cite("https://a.example/1", "A"), _cite("https://b.example/2", "B")])],
                              searches=1)
    svc, fake = _service(first, second)
    result = await svc.create_web_search_response(system_prompt="sys", user_prompt="btc flows",
                                                  model="claude-haiku-5-5", max_uses=3, reasoning_effort="low")
    assert result.text == "ETF flows were negative. Funding turned negative."
    assert result.citations == [{"url": "https://a.example/1", "title": "A"}, {"url": "https://b.example/2", "title": "B"}]
    assert result.n_searches == 3
    call = fake.calls[0]
    assert call["tools"] == [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}]
    assert call["output_config"] == {"effort": "low"} and call["system"] == "sys"
    # the resumed turn re-sends the question and the paused partial answer
    assert [m["role"] for m in fake.calls[1]["messages"]] == ["user", "assistant"]
    assert svc.get_last_usage()["web_search_requests"] == 3
    assert svc.get_last_usage()["input_tokens"] == 2000


async def test_web_search_with_no_text_is_a_named_failure() -> None:
    svc, _ = _service(_search_response([_block("server_tool_use", id="s1", name="web_search", input={})], searches=1))
    with pytest.raises(ExternalAPIError, match="web search returned no text"):
        await svc.create_web_search_response(system_prompt="", user_prompt="q")


async def test_web_search_passes_allowed_domains_to_the_tool() -> None:
    svc, fake = _service(_search_response([_block("text", text="ok", citations=None)]))
    await svc.create_web_search_response(system_prompt="", user_prompt="q", allowed_domains=["sec.gov"])
    assert fake.calls[0]["tools"][0]["allowed_domains"] == ["sec.gov"]
