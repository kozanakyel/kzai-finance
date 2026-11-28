"""Perplexity implementation using OpenAI-compatible chat completions API."""
from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator
from typing import Any

from openai import NOT_GIVEN, AsyncOpenAI

from app.config.settings import settings
from app.infra.llm.enums import PerplexityModelEnums
from app.infra.llm.interfaces import IChatCompletionModel
from app.shared.errors import ExternalAPIError


class PerplexityAgentResult:
    """Answer text plus the sources the agent searched, from /v1/agent."""

    __slots__ = ("text", "results", "model", "cost_usd")

    def __init__(self, text: str, results: list[dict], model: str, cost_usd: float | None) -> None:
        self.text = text
        self.results = results
        self.model = model
        self.cost_usd = cost_usd

    def sources_block(self, limit: int | None = None) -> str:
        lines = []
        for r in (self.results[:limit] if limit else self.results):
            title = r.get("title") or ""
            url = r.get("url") or ""
            date = r.get("date") or ""
            lines.append(f"  {title} ({date}): {url}" if date else f"  {title}: {url}")
        return "\n".join(lines)


class PerplexityService(IChatCompletionModel):
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        default_model: str = PerplexityModelEnums.SONAR,
    ):
        self.client = client or AsyncOpenAI(
            api_key=settings.perplexity_api_key,
            base_url="https://api.perplexity.ai",
        )
        self.default_model = default_model
        self._usage: dict[str, Any] | None = None

    @staticmethod
    def _normalize_usage(usage: Any | None) -> dict[str, Any]:
        if usage is None:
            return {}
        if hasattr(usage, "model_dump"):
            raw = usage.model_dump(exclude_none=True)
        elif isinstance(usage, dict):
            raw = usage
        else:
            raw = {}
        return {
            "input_tokens": raw.get("input_tokens") or raw.get("prompt_tokens"),
            "output_tokens": raw.get("output_tokens") or raw.get("completion_tokens"),
            "total_tokens": raw.get("total_tokens"),
            "raw": raw,
        }

    def get_last_usage(self) -> dict[str, Any] | None:
        return self._usage

    async def create_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 4096,
        response_format: Any | None = None,
        temperature: float = 0.2,
        search_recency_filter: str | None = None,
        search_domain_filter: list[str] | None = None,
    ) -> str:
        # Perplexity-only search controls travel in extra_body ("day" | "week" |
        # "month" | "year"; up to ~10 domains). Left None, the request is unchanged.
        extra: dict[str, Any] = {}
        if search_recency_filter:
            extra["search_recency_filter"] = search_recency_filter
        if search_domain_filter:
            extra["search_domain_filter"] = list(search_domain_filter)
        response = await self.client.chat.completions.create(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            response_format=response_format if response_format is not None else NOT_GIVEN,
            temperature=temperature,
            **({"extra_body": extra} if extra else {}),
        )
        self._usage = self._normalize_usage(getattr(response, "usage", None))
        return (response.choices[0].message.content or "").strip()

    # ── Agent API ───────────────────────────
    # Perplexity retires Sonar Chat Completions on 2026-09-27; /v1/agent is the
    # replacement. It takes `input` + optional `instructions`, a `preset`
    # (fast / low / medium / high) or a `model` (e.g. "perplexity/sonar"), and
    # web-search filters inside a tools entry. The response is a typed `output`
    # list; `output_text` is the answer and `search_results` items carry sources.
    # Measured 2026-09-17: fast ~$0.006-0.013 and 6-11 s, low ~$0.008-0.011 and
    # 14-20 s with 30-45 sources, model perplexity/sonar ~$0.005 and 10-13 s.
    AGENT_URL = "https://api.perplexity.ai/v1/agent"
    # Measured 2026-09-21: the agent endpoint answers with `x-ratelimit-limit: 1`
    # on this account, i.e. one in-flight request at a time. Two calls fired
    # through asyncio.gather returned 200 + 429 (`retry-after: 1`) every day
    # from 2026-09-18 to 2026-09-21; the same two calls in sequence both
    # returned 200. So agent calls are serialised process-wide through this
    # semaphore and a 429 is retried after the server's Retry-After.
    AGENT_MAX_ATTEMPTS = 3
    AGENT_RETRY_BASE_S = 2.0
    _agent_slot: tuple[asyncio.AbstractEventLoop, asyncio.Semaphore] | None = None

    @classmethod
    def _agent_semaphore(cls) -> asyncio.Semaphore:
        # One semaphore per event loop: a Semaphore waited on from a second loop
        # raises, and pytest gives every test its own loop.
        loop = asyncio.get_running_loop()
        if cls._agent_slot is None or cls._agent_slot[0] is not loop:
            cls._agent_slot = (loop, asyncio.Semaphore(1))
        return cls._agent_slot[1]

    async def create_agent_response(
        self,
        user_prompt: str,
        instructions: str | None = None,
        preset: str | None = "fast",
        model: str | None = None,
        max_output_tokens: int = 1200,
        search_recency_filter: str | None = None,
        search_domain_filter: list[str] | None = None,
        timeout_s: float = 120.0,
    ) -> "PerplexityAgentResult":
        import httpx

        body: dict[str, Any] = {"input": user_prompt, "max_output_tokens": max_output_tokens}
        if model:
            body["model"] = model
        elif preset:
            body["preset"] = preset
        if instructions:
            body["instructions"] = instructions
        filters: dict[str, Any] = {}
        if search_recency_filter:
            filters["search_recency_filter"] = search_recency_filter
        if search_domain_filter:
            filters["search_domain_filter"] = list(search_domain_filter)
        body["tools"] = [{"type": "web_search", **({"filters": filters} if filters else {})}]

        headers = {"Authorization": f"Bearer {settings.perplexity_api_key}"}
        async with self._agent_semaphore():
            async with httpx.AsyncClient(timeout=timeout_s) as client:
                for attempt in range(1, self.AGENT_MAX_ATTEMPTS + 1):
                    response = await client.post(self.AGENT_URL, json=body, headers=headers)
                    if response.status_code != 429 or attempt == self.AGENT_MAX_ATTEMPTS:
                        break
                    retry_after = response.headers.get("retry-after")
                    try:
                        delay = max(float(retry_after), self.AGENT_RETRY_BASE_S)
                    except (TypeError, ValueError):
                        delay = self.AGENT_RETRY_BASE_S * attempt
                    await asyncio.sleep(delay)
        if response.status_code != 200:
            raise ExternalAPIError(
                f"Perplexity agent HTTP {response.status_code}: {response.text[:300]}"
            )
        data = response.json()
        text = data.get("output_text") or "".join(
            part.get("text", "")
            for item in data.get("output", [])
            if item.get("type") == "message"
            for part in item.get("content", [])
        )
        results: list[dict[str, Any]] = [
            r
            for item in data.get("output", [])
            if item.get("type") == "search_results"
            for r in item.get("results", [])
        ]
        usage = data.get("usage") or {}
        cost = ((usage.get("cost") or {}).get("total_cost")) if isinstance(usage, dict) else None
        self._usage = {
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "total_cost_usd": cost,
        }
        return PerplexityAgentResult(
            text=(text or "").strip(),
            results=results,
            model=str(data.get("model", "")),
            cost_usd=float(cost) if cost is not None else None,
        )

    async def stream_chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_tokens: int = 4096,
        response_format: Any | None = None,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        stream = await self.client.chat.completions.create(
            model=model or self.default_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
            max_tokens=max_tokens,
            response_format=response_format if response_format is not None else NOT_GIVEN,
            temperature=temperature,
        )
        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if not content:
                continue
            for line in re.findall(r"[^\n]+|\n", content):
                yield line
