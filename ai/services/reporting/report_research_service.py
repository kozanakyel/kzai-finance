"""Research service that gathers source-backed evidence for the report."""

from __future__ import annotations

import asyncio
import json
import re
from collections import OrderedDict
from datetime import date
from urllib.parse import urlparse

from langsmith import traceable

from ai.prompts.reporting.research_prompt import REPORT_RESEARCH_SYSTEM_PROMPT
from core.config.settings import settings
from core.domain.reporting import EvidenceBundle, EvidenceItem
from infra.libs.logger import get_logger
from infra.llm.openai_service import OpenAIResponseResult, OpenAIService
from infra.llm.perplexity_service import PerplexityService
from infra.services.brightdata_service import BrightDataWebUnlockerClient
from infra.services.tavily_service import (
    TavilyExtractResult,
    TavilySearchResult,
    TavilyService,
)

logger = get_logger("ai.services.reporting.research")


class ReportResearchService:
    """Collect and normalize web evidence for daily BTC reports."""

    def __init__(
        self,
        openai_service: OpenAIService | None = None,
        tavily_service: TavilyService | None = None,
        brightdata_client: BrightDataWebUnlockerClient | None = None,
        perplexity_service: PerplexityService | None = None,
        max_sources: int | None = None,
    ) -> None:
        self.openai_service = openai_service or OpenAIService()
        self.tavily_service = tavily_service or TavilyService()
        self.brightdata_client = brightdata_client or BrightDataWebUnlockerClient()
        self.perplexity_service = perplexity_service or PerplexityService()
        self.max_sources = max_sources or settings.report_max_sources

    @traceable(
        run_type="llm",
        name="report_research_service",
        tags=["report_research"],
        metadata={"version": "1.0"},
    )
    async def execute(
        self,
        prompt: str,
    ) -> EvidenceBundle:
        """Collect and normalize web evidence for daily reports.

        Args:
            prompt: ``json.dumps({"symbol": str, "asset": str, "report_date": str,
                    "latest_close": float|null, "max_sources": int|null}, ensure_ascii=False)``
        """
        params = json.loads(prompt)
        symbol = params["symbol"]
        asset = params["asset"]
        report_date = date.fromisoformat(params["report_date"])
        latest_close = params.get("latest_close")
        max_sources = params.get("max_sources")

        source_limit = max_sources or self.max_sources
        query = self._build_query(
            asset=asset,
            symbol=symbol,
            report_date=report_date,
            latest_close=latest_close,
        )
        warnings: list[str] = []

        openai_result, tavily_result, macro_items = await asyncio.gather(
            self._safe_openai_search(query),
            self._safe_tavily_search(query, source_limit),
            self._safe_macro_search(report_date.isoformat(), symbol),
        )

        combined = OrderedDict()
        for candidate in self._iter_openai_sources(openai_result):
            combined.setdefault(candidate["url"], candidate)
        for item in tavily_result.results:
            url = item.get("url")
            if not url:
                continue
            existing = combined.get(url)
            if existing is None:
                combined[url] = {
                    "url": url,
                    "title": item.get("title") or url,
                    "source": self._domain_from_url(url),
                    "summary": item.get("content", ""),
                    "raw_content": item.get("raw_content") or "",
                }
                continue
            if not existing.get("summary"):
                existing["summary"] = item.get("content", "")
            if not existing.get("raw_content"):
                existing["raw_content"] = item.get("raw_content") or ""

        if not combined:
            warnings.append(
                "No external evidence sources were collected for the report."
            )
            result = EvidenceBundle(
                query=query,
                summary=openai_result.text if openai_result else "",
                warnings=warnings,
            )
            logger.info({"message": "execute_done", "response": str(result.summary)[:500], "ai_service": "ReportResearchService"})
            return result

        chosen_urls = list(combined.keys())[:source_limit]
        extracted = await self._safe_extract(chosen_urls)
        extracted_by_url = {item.get("url"): item for item in extracted.results}

        evidence_items: list[EvidenceItem] = list(macro_items)
        for rank, url in enumerate(chosen_urls, start=1):
            base = combined[url]
            extracted_item = extracted_by_url.get(url, {})
            raw_content = (
                base.get("raw_content") or extracted_item.get("raw_content") or ""
            )
            if not raw_content:
                raw_content = await self._safe_brightdata_fetch(url, warnings)
            raw_snippet = (
                base.get("summary") or extracted_item.get("raw_content", "")[:500]
            )
            clean_summary = self._clean_text(
                base.get("summary") or raw_snippet, max_chars=1200
            )
            clean_snippet = self._clean_text(raw_snippet, max_chars=500)
            evidence_items.append(
                EvidenceItem(
                    url=url,
                    title=base.get("title") or url,
                    source=base.get("source") or self._domain_from_url(url),
                    summary=clean_summary,
                    snippet=clean_snippet,
                    raw_content=raw_content[:4000],
                    published_at=base.get("published_at"),
                    rank=rank,
                )
            )

        if extracted.failed_results:
            warnings.append(
                f"Extraction failed for {len(extracted.failed_results)} source(s); partial summaries were used."
            )

        result = EvidenceBundle(
            query=query,
            summary=openai_result.text if openai_result else tavily_result.answer or "",
            items=evidence_items,
            warnings=warnings,
        )
        logger.info({"message": "execute_done", "response": str(result.summary)[:500], "ai_service": "ReportResearchService"})
        return result

    def _build_query(
        self, asset: str, symbol: str, report_date: date, latest_close: float | None
    ) -> str:
        price_context = (
            f" Latest close: {latest_close:.2f}." if latest_close is not None else ""
        )
        return (
            f"{asset} ({symbol}) market drivers, macro catalysts, regulatory updates, ETF flows, "
            f"and risk headlines for {report_date.isoformat()}.{price_context}"
        )

    async def _safe_openai_search(self, query: str) -> OpenAIResponseResult | None:
        try:
            return await self.openai_service.create_web_search_response(
                system_prompt=REPORT_RESEARCH_SYSTEM_PROMPT,
                user_prompt=query,
                max_output_tokens=1200,
                reasoning_effort="low",
                max_tool_calls=1,
                include_sources=True,
            )
        except Exception as exc:
            logger.warning(
                {"message": "report_openai_search_failed", "error": str(exc)}
            )
            return None

    async def _safe_tavily_search(
        self, query: str, max_results: int
    ) -> TavilySearchResult:
        empty = TavilySearchResult(
            query=query, results=[], images=[], response_time=0.0, answer=None, raw={}
        )
        for time_range in ("day", "week"):
            try:
                result = await self.tavily_service.search(
                    query=query,
                    topic="finance",
                    search_depth="advanced",
                    max_results=max_results,
                    include_answer="basic",
                    include_raw_content="markdown",
                    time_range=time_range,
                )
                if result.results:
                    return result
                logger.debug(
                    "Tavily time_range=%s returned 0 results, retrying with next range",
                    time_range,
                )
            except Exception as exc:
                logger.warning(
                    {
                        "message": "report_tavily_search_failed",
                        "time_range": time_range,
                        "error": str(exc),
                    }
                )
        return empty

    async def _safe_extract(self, urls: list[str]) -> TavilyExtractResult:
        if not urls:
            return TavilyExtractResult(results=[], failed_results=[], raw={})
        try:
            return await self.tavily_service.extract(urls)
        except Exception as exc:
            logger.warning(
                {"message": "report_tavily_extract_failed", "error": str(exc)}
            )
            return TavilyExtractResult(
                results=[], failed_results=[{"url": url} for url in urls], raw={}
            )

    async def _safe_brightdata_fetch(self, url: str, warnings: list[str]) -> str:
        try:
            payload = await self.brightdata_client.fetch(url)
            return str(payload.get("body", ""))[:4000]
        except Exception as exc:
            warnings.append(f"Unable to fetch full text for source: {url}")
            logger.warning(
                {
                    "message": "report_brightdata_fetch_failed",
                    "url": url,
                    "error": str(exc),
                }
            )
            return ""

    def _iter_openai_sources(self, result: OpenAIResponseResult | None):
        if result is None:
            return []
        sources = []
        for citation in result.citations:
            url = citation.get("url")
            if not url:
                continue
            sources.append(
                {
                    "url": url,
                    "title": citation.get("title") or url,
                    "source": self._domain_from_url(url),
                    "summary": "",
                    "raw_content": "",
                }
            )
        for call in result.tool_calls:
            for source in call.get("sources", []) or []:
                url = source.get("url")
                if not url:
                    continue
                sources.append(
                    {
                        "url": url,
                        "title": source.get("title") or url,
                        "source": source.get("domain") or self._domain_from_url(url),
                        "summary": source.get("snippet", "")
                        or source.get("content", ""),
                        "published_at": source.get("published_at"),
                        "raw_content": "",
                    }
                )
        return sources

    async def _safe_macro_search(
        self, report_date_iso: str, symbol: str
    ) -> list[EvidenceItem]:
        """Fetch global macro context via Perplexity Sonar."""
        try:
            from ai.prompts.reporting.macro_research_prompt import (
                MACRO_RESEARCH_SYSTEM_PROMPT,
                build_macro_research_prompt,
            )

            response = await self.perplexity_service.create_chat_completion(
                system_prompt=MACRO_RESEARCH_SYSTEM_PROMPT,
                user_prompt=build_macro_research_prompt(report_date_iso, symbol),
                max_tokens=1024,
            )
            if response:
                return [
                    EvidenceItem(
                        url="perplexity://macro-context",
                        title=f"Global Macro Context — {report_date_iso}",
                        source="Perplexity Sonar",
                        summary=self._clean_text(response, max_chars=800),
                        snippet=self._clean_text(response, max_chars=300),
                        raw_content=response[:2000],
                        published_at=report_date_iso,
                        rank=0,
                    )
                ]
        except Exception as exc:
            logger.warning({"message": "macro_research_failed", "error": str(exc)})
        return []

    @staticmethod
    def _clean_text(text: str, max_chars: int = 400) -> str:
        """Strip HTML tags and base64 data URIs, then truncate."""
        if not text:
            return ""
        text = re.sub(r"data:[a-zA-Z0-9+/;=,\s]{20,}", "", text)
        text = re.sub(r"<[^>]{1,200}>", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:max_chars]

    @staticmethod
    def _domain_from_url(url: str) -> str:
        return urlparse(url).netloc.replace("www.", "") or "unknown"
