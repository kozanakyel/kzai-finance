"""Tavily Search service.

Three async search operations:
  - search(query)             – full search with structured results
  - get_search_context(query) – plain context string for RAG pipelines
  - qna_search(query)         – concise answer string for LLM Q&A

One async extraction operation:
  - extract(urls)             – scrape raw content from up to 20 URLs

Uses the official tavily-python AsyncTavilyClient under the hood.
API key is loaded from settings.tavily_api_key (TAVILY_API_KEY in .env).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tavily import AsyncTavilyClient

from app.config.settings import settings
from app.infra.services.tracing import traceable
from app.shared.logger import get_logger

# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class TavilySearchResult:
    """Structured result from a Tavily search query.

    results:
        List of ranked search results, each dict has:
        {title, url, content, score, raw_content (optional), favicon (optional)}

    answer:
        LLM-generated answer to the query. Only populated when
        include_answer=True was passed to search().

    Properties:
        top_url     - URL of the highest-ranked result, or None.
        context_text - All result content joined into one string for RAG.
    """

    query: str
    results: list[dict[str, Any]]
    images: list[dict[str, Any]]
    response_time: float
    answer: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def top_url(self) -> str | None:
        """URL of the highest-ranked result, or None if no results."""
        if not self.results:
            return None
        return self.results[0].get("url")

    @property
    def context_text(self) -> str:
        """All result content blocks joined into a single string for RAG use."""
        return "\n\n".join(
            r.get("content", "") for r in self.results if r.get("content")
        )


@dataclass(slots=True)
class TavilyExtractResult:
    """Result from a Tavily extract operation.

    results:
        List of successfully extracted pages, each dict has:
        {url, raw_content, images (optional)}

    failed_results:
        List of URLs that could not be extracted.
    """

    results: list[dict[str, Any]]
    failed_results: list[dict[str, Any]]
    raw: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class TavilyService:
    """Async Tavily search and extract service.

    Methods:
        search(query, ...)           -> TavilySearchResult
        get_search_context(query)    -> str   (ready-to-use RAG context)
        qna_search(query)            -> str   (concise answer string)
        extract(urls)                -> TavilyExtractResult
    """

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key or settings.tavily_api_key
        self._client = AsyncTavilyClient(api_key=self._api_key)
        self._logger = get_logger("infra.services.tavily")

    @traceable(
        run_type="tool",
        name="tavily_search",
        tags=["tavily_search"],
        metadata={"version": "1.0"},
    )
    async def search(
        self,
        query: str,
        search_depth: str = "basic",
        topic: str = "general",
        max_results: int = 5,
        include_answer: bool | str = False,
        time_range: str | None = None,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
        include_raw_content: bool | str = False,
        include_images: bool = False,
    ) -> TavilySearchResult:
        """Execute a Tavily web search and return structured results.

        Args:
            query:               The search query string.
            search_depth:        "basic" (1 credit), "advanced" (2 credits),
                                 "fast" (1 credit), or "ultra-fast" (1 credit).
            topic:               "general", "news", or "finance".
            max_results:         Maximum number of results to return (0-20).
            include_answer:      True/"basic" for a quick LLM answer,
                                 "advanced" for a detailed answer.
            time_range:          Filter by publish date: "day", "week", "month", "year".
            include_domains:     Restrict results to these domains.
            exclude_domains:     Exclude results from these domains.
            include_raw_content: True/"markdown" to include full page content.
            include_images:      Also include image search results.

        Returns:
            TavilySearchResult with ranked results, optional answer, and images.
        """
        kwargs: dict[str, Any] = {
            "search_depth": search_depth,
            "topic": topic,
            "max_results": max_results,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "include_images": include_images,
        }
        if time_range is not None:
            kwargs["time_range"] = time_range
        if include_domains:
            kwargs["include_domains"] = include_domains
        if exclude_domains:
            kwargs["exclude_domains"] = exclude_domains

        self._logger.info("tavily_search query=%r depth=%s topic=%s", query, search_depth, topic)
        raw = await self._client.search(query, **kwargs)
        self._logger.info(
            "tavily_search_done results=%d response_time=%.2fs",
            len(raw.get("results", [])),
            raw.get("response_time", 0.0),
        )
        return TavilySearchResult(
            query=raw.get("query", query),
            results=raw.get("results", []),
            images=raw.get("images", []),
            response_time=raw.get("response_time", 0.0),
            answer=raw.get("answer"),
            raw=raw,
        )

    async def get_search_context(
        self,
        query: str,
        search_depth: str = "basic",
        max_results: int = 5,
        max_tokens: int = 4000,
    ) -> str:
        """Return a plain context string ready for use in RAG pipelines.

        Calls Tavily's get_search_context endpoint which returns a single
        string with the most relevant content from top results.

        Args:
            query:        The search query.
            search_depth: "basic" or "advanced".
            max_results:  Maximum number of sources to include.
            max_tokens:   Approximate max tokens in the returned context.

        Returns:
            A plain string of aggregated search context.
        """
        self._logger.info("tavily_context query=%r", query)
        context: str = await self._client.get_search_context(
            query,
            search_depth=search_depth,
            max_results=max_results,
            max_tokens=max_tokens,
        )
        self._logger.info("tavily_context_done chars=%d", len(context))
        return context

    async def qna_search(
        self,
        query: str,
        search_depth: str = "advanced",
        max_results: int = 5,
    ) -> str:
        """Return a concise, LLM-generated answer to a question.

        Uses Tavily's qna_search which is optimised for direct Q&A responses.
        Ideal for feeding answers directly into LLM context.

        Args:
            query:        The question to answer.
            search_depth: "basic" or "advanced" (default "advanced" for accuracy).
            max_results:  Maximum number of sources to use for the answer.

        Returns:
            A concise answer string.
        """
        self._logger.info("tavily_qna query=%r", query)
        answer: str = await self._client.qna_search(
            query,
            search_depth=search_depth,
            max_results=max_results,
        )
        self._logger.info("tavily_qna_done answer_len=%d", len(answer))
        return answer

    async def extract(self, urls: list[str]) -> TavilyExtractResult:
        """Extract raw content from one or more URLs (up to 20).

        Args:
            urls: List of URLs to extract content from (max 20).

        Returns:
            TavilyExtractResult with results and failed_results lists.
        """
        self._logger.info("tavily_extract urls=%d", len(urls))
        raw = await self._client.extract(urls=urls)
        self._logger.info(
            "tavily_extract_done ok=%d failed=%d",
            len(raw.get("results", [])),
            len(raw.get("failed_results", [])),
        )
        return TavilyExtractResult(
            results=raw.get("results", []),
            failed_results=raw.get("failed_results", []),
            raw=raw,
        )


# Module-level singleton
TAVILY_SERVICE = TavilyService()
