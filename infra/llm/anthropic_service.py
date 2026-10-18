"""Anthropic (Claude) implementation of the chat completion service interface."""
from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Any

from anthropic import AsyncAnthropic

from core.config.settings import settings
from core.exceptions.errors import ExternalAPIError
from core.llm.enums import ClaudeModelEnums
from core.llm.interfaces import IChatCompletionModel, ToolTurn, WebSearchResult

# The callers speak OpenAI's effort names; Claude's effort scale has no 'minimal'.
_EFFORT = {"minimal": "low", "low": "low", "medium": "medium", "high": "high", "xhigh": "xhigh", "max": "max"}

# Claude's stop reasons in the finish_reason vocabulary the callers already read.
_FINISH = {"end_turn": "stop", "stop_sequence": "stop", "tool_use": "tool_calls", "max_tokens": "length"}

# The assistant message a tool turn returns carries Claude's own content blocks under
# this key, so the next turn sends them back unmodified: with thinking on (the default
# on the 5.5 models) a tool result must follow the thinking block that asked for it.
RAW_CONTENT_KEY = "anthropic_content"


class AnthropicService(IChatCompletionModel):
    """Messages API adapter.

    Three differences from the OpenAI-shaped adapters, all handled here:
    * the system prompt is a parameter, not a message;
    * ``response_format`` is not sent (the callers' prompts ask for JSON and the
      services extract it), and neither is ``temperature``: the 5.5 models reject any
      non-default sampling value;
    * thinking is on by default and shares ``max_tokens`` with the visible answer, and
      ``reasoning_effort`` maps to ``output_config.effort``.
    """

    def __init__(
        self,
        client: AsyncAnthropic | None = None,
        default_model: str = ClaudeModelEnums.HAIKU_5_5,
    ):
        self.client = client or AsyncAnthropic(api_key=settings.anthropic_api_key or None)
        self.default_model = default_model
        self._usage: dict[str, Any] | None = None
        # The tool schemas of the last turn that offered tools. A transcript that holds
        # tool_use blocks must still declare them; the no-tools final turn of a tool
        # loop resends them with tool_choice "none".
        self._last_tools: list[dict[str, Any]] = []

    @staticmethod
    def _normalize_usage(usage: Any | None) -> dict[str, Any]:
        if usage is None:
            return {}
        raw = usage.model_dump(exclude_none=True) if hasattr(usage, "model_dump") else dict(usage)
        cached = int(raw.get("cache_read_input_tokens") or 0) + int(raw.get("cache_creation_input_tokens") or 0)
        tokens_in = int(raw.get("input_tokens") or 0) + cached
        tokens_out = int(raw.get("output_tokens") or 0)
        return {"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": tokens_in + tokens_out, "raw": raw}

    def get_last_usage(self) -> dict[str, Any] | None:
        return self._usage

    @staticmethod
    def _effort_kw(reasoning_effort: str | None) -> dict[str, Any]:
        effort = _EFFORT.get(reasoning_effort or "")
        return {"output_config": {"effort": effort}} if effort else {}

    @staticmethod
    def _text_of(response: Any) -> str:
        return "".join(b.text for b in response.content if b.type == "text").strip()

    @staticmethod
    def _check_refusal(response: Any, model: str) -> None:
        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None) if details else None
            raise ExternalAPIError(f"Anthropic declined the request (model={model}, category={category})")

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
    ) -> str:
        resolved_model = model or self.default_model
        kwargs: dict[str, Any] = dict(
            model=resolved_model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": user_prompt}],
            **self._effort_kw(reasoning_effort),
        )
        if system_prompt:
            kwargs["system"] = system_prompt
        response = await self.client.messages.create(**kwargs)
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        self._check_refusal(response, resolved_model)
        content = self._text_of(response)
        # Same contract as the OpenAI adapter: an empty answer is a failure that names
        # its cause. The usual one is thinking spending the whole max_tokens.
        if not content:
            raise ExternalAPIError(
                f"Anthropic returned no text (model={resolved_model}, stop_reason={response.stop_reason}, "
                f"max_tokens={max_tokens}, output_tokens={self._usage.get('output_tokens')}). "
                f"If stop_reason is 'max_tokens', thinking used the budget — raise max_tokens or lower effort."
            )
        return content

    async def create_web_search_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 16_000,
        max_uses: int = 3,
        tool_type: str = "web_search_20250305",
        allowed_domains: list[str] | None = None,
        reasoning_effort: str | None = None,
        max_continuations: int = 3,
    ) -> WebSearchResult:
        """Claude answering from Anthropic's server-side web search tool.

        The search runs on Anthropic's side; the answer comes back as text blocks whose
        citations carry the source URLs. A long search loop stops with ``pause_turn``;
        the turn is re-sent with the partial answer so the server resumes it.

        ``tool_type``: Haiku 5.5 takes only the basic ``web_search_20250305`` (with
        ``web_search_20260209`` every search errored in the 2026-10-18 trial); the
        ``_20260209`` version (dynamic filtering) is for Sonnet/Opus and returns no
        citation fields. Each search is billed on top of tokens ($10 per 1,000).
        Raises ``ExternalAPIError`` on a refusal or an empty answer.
        """
        resolved_model = model or self.default_model
        tool: dict[str, Any] = {"type": tool_type, "name": "web_search", "max_uses": max_uses}
        if allowed_domains:
            tool["allowed_domains"] = allowed_domains
        messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]
        texts: list[str] = []
        citations: dict[str, dict[str, str]] = {}
        tokens_in = tokens_out = searches = 0
        for _ in range(max_continuations + 1):
            kwargs: dict[str, Any] = dict(
                model=resolved_model, max_tokens=max_tokens, messages=messages, tools=[tool],
                **self._effort_kw(reasoning_effort),
            )
            if system_prompt:
                kwargs["system"] = system_prompt
            response = await self.client.messages.create(**kwargs)
            self._check_refusal(response, resolved_model)
            usage = self._normalize_usage(getattr(response, "usage", None))
            tokens_in += usage.get("input_tokens") or 0
            tokens_out += usage.get("output_tokens") or 0
            server_use = getattr(getattr(response, "usage", None), "server_tool_use", None)
            searches += int(getattr(server_use, "web_search_requests", 0) or 0)
            for block in response.content:
                if getattr(block, "type", None) != "text":
                    continue
                texts.append(block.text)
                for cite in getattr(block, "citations", None) or []:
                    url = getattr(cite, "url", None)
                    if url and url not in citations:
                        citations[url] = {"url": url, "title": getattr(cite, "title", None) or ""}
            if response.stop_reason != "pause_turn":
                break
            messages.append({"role": "assistant", "content": response.content})
        self._usage = {"input_tokens": tokens_in, "output_tokens": tokens_out,
                       "total_tokens": tokens_in + tokens_out, "web_search_requests": searches}
        text = "".join(texts).strip()
        if not text:
            raise ExternalAPIError(
                f"Anthropic web search returned no text (model={resolved_model}, "
                f"stop_reason={response.stop_reason}, searches={searches})"
            )
        return WebSearchResult(text=text, citations=list(citations.values()), n_searches=searches)

    @staticmethod
    def _tools_to_anthropic(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for tool in tools:
            fn = tool.get("function", tool)
            out.append({
                "name": fn["name"],
                "description": fn.get("description", ""),
                "input_schema": fn.get("parameters") or {"type": "object", "properties": {}},
            })
        return out

    @staticmethod
    def _transcript_to_anthropic(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
        """OpenAI-format transcript -> (system, Messages API messages). Tool results become
        ``tool_result`` blocks; consecutive results share one user message."""
        system_parts: list[str] = []
        out: list[dict[str, Any]] = []
        for message in messages:
            role = message.get("role")
            if role == "system":
                system_parts.append(str(message.get("content") or ""))
            elif role == "tool":
                block = {"type": "tool_result", "tool_use_id": message.get("tool_call_id", ""),
                         "content": str(message.get("content") or "")}
                last = out[-1] if out else None
                if last and last["role"] == "user" and isinstance(last["content"], list) \
                        and all(b.get("type") == "tool_result" for b in last["content"]):
                    last["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
            elif role == "assistant":
                blocks = message.get(RAW_CONTENT_KEY)
                if blocks is None:
                    blocks = [{"type": "text", "text": message["content"]}] if message.get("content") else []
                    for call in message.get("tool_calls") or []:
                        fn = call.get("function") or {}
                        blocks.append({"type": "tool_use", "id": call.get("id", ""), "name": fn.get("name", ""),
                                       "input": json.loads(fn.get("arguments") or "{}")})
                out.append({"role": "assistant", "content": blocks})
            else:
                out.append({"role": "user", "content": message.get("content") or ""})
        return "\n\n".join(p for p in system_parts if p), out

    async def create_tool_turn(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
    ) -> ToolTurn:
        """One Messages API turn over an OpenAI-format transcript (plan 019 stage 4).

        With no tools offered but tool blocks already in the transcript, the last tool
        list is resent with ``tool_choice: none``: the API wants the tools declared, and
        the unchanged list keeps the prompt prefix stable."""
        resolved_model = model or self.default_model
        system, converted = self._transcript_to_anthropic(messages)
        kwargs: dict[str, Any] = dict(
            model=resolved_model, max_tokens=max_tokens, messages=converted, **self._effort_kw(reasoning_effort),
        )
        if system:
            kwargs["system"] = system
        if tools:
            self._last_tools = self._tools_to_anthropic(tools)
            kwargs["tools"] = self._last_tools
            kwargs["tool_choice"] = {"type": "auto"}
        elif self._last_tools and any(m.get("role") == "tool" for m in messages):
            kwargs["tools"] = self._last_tools
            kwargs["tool_choice"] = {"type": "none"}
        response = await self.client.messages.create(**kwargs)
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        self._check_refusal(response, resolved_model)
        calls = [
            {"id": b.id, "name": b.name, "arguments": dict(b.input or {})}
            for b in response.content if b.type == "tool_use"
        ]
        text = self._text_of(response)
        assistant: dict[str, Any] = {"role": "assistant", "content": text, RAW_CONTENT_KEY: list(response.content)}
        if calls:
            assistant["tool_calls"] = [
                {"id": c["id"], "type": "function",
                 "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)}}
                for c in calls
            ]
        return ToolTurn(content=text, tool_calls=calls, finish_reason=_FINISH.get(response.stop_reason, response.stop_reason or "stop"),
                        assistant_message=assistant)

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 8192,
        response_format: Any | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        kwargs: dict[str, Any] = dict(
            model=model or self.default_model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": user_prompt}],
        )
        if system_prompt:
            kwargs["system"] = system_prompt
        async with self.client.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                for line in re.findall(r"[^\n]+|\n", text):
                    yield line
            final = await stream.get_final_message()
        self._usage = self._normalize_usage(getattr(final, "usage", None))
