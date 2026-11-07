"""Real-data tests for TavilyService — no mocks.

All tests hit the live Tavily API.
Results are printed so you can inspect the full response structure.
"""

from __future__ import annotations

from typing import Any

import pytest
import pytest_asyncio

from app.config.settings import settings
from app.infra.services.tavily_service import (
    TAVILY_SERVICE,
    TavilyExtractResult,
    TavilySearchResult,
    TavilyService,
)


def _safe(text: str, n: int = 300) -> str:
    """Truncate and strip non-ASCII for Windows terminal compatibility."""
    if len(text) > n:
        text = text[:n] + "..."
    return text.encode("ascii", errors="replace").decode("ascii")


def _require_key() -> None:
    if not settings.tavily_api_key.strip():
        pytest.skip("TAVILY_API_KEY is required for real-data API tests.")


def _print_result(label: str, data: Any) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}")
    if isinstance(data, dict):
        for key, value in data.items():
            val_str = repr(value)
            if len(val_str) > 300:
                val_str = val_str[:300] + "... [truncated]"
            print(f"  {key}: {val_str}")
    else:
        print(f"  {_safe(str(data), 600)}")
    print(f"{'=' * 60}\n")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def svc() -> TavilyService:
    _require_key()
    return TavilyService()


# ---------------------------------------------------------------------------
# Configuration tests (no network call)
# ---------------------------------------------------------------------------


def test_singleton_is_configured():
    """Verify the module-level singleton loads the API key from settings."""
    _require_key()
    print(f"\n[singleton] api_key prefix: {settings.tavily_api_key[:8]}...")
    assert TAVILY_SERVICE is not None
    assert TAVILY_SERVICE._api_key == settings.tavily_api_key
    assert TAVILY_SERVICE._api_key.startswith("tvly-")


# ---------------------------------------------------------------------------
# Real network tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_search_returns_structured_result(svc: TavilyService):
    """Search for a simple query and verify the result structure."""
    query = "Bitcoin price today"
    result = await svc.search(query, max_results=3)

    _print_result(
        "test_search_returns_structured_result",
        {
            "query": result.query,
            "num_results": len(result.results),
            "response_time": result.response_time,
            "top_url": result.top_url,
            "context_preview": _safe(result.context_text, 400),
        },
    )

    assert isinstance(result, TavilySearchResult)
    assert result.query == query
    assert isinstance(result.results, list)
    assert len(result.results) > 0
    assert result.response_time > 0
    assert result.top_url is not None
    assert isinstance(result.context_text, str)
    assert len(result.context_text) > 0


@pytest.mark.asyncio
async def test_search_with_answer_included(svc: TavilyService):
    """Search with include_answer=True and verify the answer field is populated."""
    query = "What is the market cap of Bitcoin?"
    result = await svc.search(query, include_answer=True, max_results=3)

    print(f"\n[search+answer] answer: {_safe(result.answer or '', 400)}")
    print(f"[search+answer] results: {len(result.results)}")

    assert isinstance(result, TavilySearchResult)
    assert result.answer is not None
    assert len(result.answer) > 0
    assert len(result.results) > 0


@pytest.mark.asyncio
async def test_search_news_topic(svc: TavilyService):
    """Search using the news topic for real-time results."""
    query = "cryptocurrency news"
    result = await svc.search(query, topic="news", max_results=5, time_range="week")

    print(f"\n[news search] results: {len(result.results)}")
    for r in result.results[:3]:
        print(f"  - {_safe(r.get('title', ''), 80)} | {r.get('url', '')[:60]}")

    assert isinstance(result, TavilySearchResult)
    assert len(result.results) > 0
    for r in result.results:
        assert "title" in r
        assert "url" in r
        assert "content" in r
        assert "score" in r


@pytest.mark.asyncio
async def test_get_search_context_returns_string(svc: TavilyService):
    """get_search_context should return a plain string for RAG pipelines."""
    query = "Ethereum blockchain fundamentals"
    context = await svc.get_search_context(query, max_results=3)

    print(f"\n[context] type={type(context).__name__}  chars={len(context)}")
    print(f"[context] preview: {_safe(context, 500)}")

    assert isinstance(context, str)
    assert len(context) > 0


@pytest.mark.asyncio
async def test_qna_search_returns_answer_string(svc: TavilyService):
    """qna_search should return a concise answer string."""
    query = "Who is Satoshi Nakamoto?"
    answer = await svc.qna_search(query)

    print(f"\n[qna] answer: {_safe(answer, 400)}")

    assert isinstance(answer, str)
    assert len(answer) > 0


@pytest.mark.asyncio
async def test_extract_returns_content(svc: TavilyService):
    """extract should return raw content from a list of URLs."""
    urls = [
        "https://en.wikipedia.org/wiki/Bitcoin",
        "https://en.wikipedia.org/wiki/Ethereum",
    ]
    result = await svc.extract(urls)

    print(f"\n[extract] ok={len(result.results)}  failed={len(result.failed_results)}")
    for r in result.results:
        preview = _safe(r.get("raw_content", ""), 200)
        print(f"  url={r.get('url', '')}  content_len={len(r.get('raw_content', ''))}")
        print(f"  preview: {preview}")

    assert isinstance(result, TavilyExtractResult)
    assert isinstance(result.results, list)
    assert isinstance(result.failed_results, list)
    assert len(result.results) > 0
    for r in result.results:
        assert "url" in r
        assert "raw_content" in r
        assert len(r["raw_content"]) > 0
