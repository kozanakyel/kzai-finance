"""NewspaperAgent — multi-source parallel search aggregator.

Takes a single symbol (e.g. BTCUSDT), generates 6 search queries via LLM,
dispatches each query to a dedicated search tool in parallel, and aggregates
all results into a NewspaperResult with full untruncated content.

1:1 query-to-tool mapping:
    macro_economic       → Tavily advanced news search
    regulatory_political → Groq Compound Mini (autonomous web search)
    market_analysis      → OpenAI Web Search (GPT-5-mini)
    geopolitical_global  → Perplexity Sonar (built-in web search via chat)
    technical_trading    → Groq Compound (web search; was xAI Web until 2026-09-17)
    social_pulse         → Tavily, social domains, last day (was xAI X Search until 2026-09-17)
"""

from __future__ import annotations

import asyncio
import json

from langsmith import traceable

from ai.schemas.crypto.newspaper_response import (
    NewspaperQueries,
    NewspaperResult,
    SourceResult,
)
from ai.prompts.crypto.newspaper_query_prompt import build_newspaper_query_prompt
from ai.prompts.crypto.newspaper_search_prompt import (
    NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
    NEWSPAPER_X_SEARCH_SYSTEM_PROMPT,
    build_newspaper_x_search_prompt,
)
from ai.services.crypto.newspaper_query_service import NewspaperQueryService
from core.llm.enums import (
    GroqModelEnums,
    OpenAIModelEnums,
    PerplexityModelEnums,
    XAIModelEnums,
)
from infra.libs.logger import get_logger
from infra.llm.groq_service import GroqService
from infra.llm.openai_service import OpenAIService
from infra.llm.perplexity_service import PerplexityService
from infra.llm.xai_service import XAIService
from infra.services.tavily_service import TavilyService
from utils.symbols import symbol_to_asset

logger = get_logger("ai.agents.newspaper")


class NewspaperAgent:
    """Multi-source newspaper-style research agent.

    Generates targeted search queries via LLM, executes them across 6
    search providers in parallel, and returns a unified NewspaperResult.
    """

    def __init__(
        self,
        query_service: NewspaperQueryService | None = None,
        tavily_service: TavilyService | None = None,
        groq_service: GroqService | None = None,
        openai_service: OpenAIService | None = None,
        perplexity_service: PerplexityService | None = None,
        xai_service: XAIService | None = None,
    ) -> None:
        self.query_service = query_service or NewspaperQueryService()
        self.tavily_service = tavily_service or TavilyService()
        self.groq_service = groq_service or GroqService()
        self.openai_service = openai_service or OpenAIService()
        self.perplexity_service = perplexity_service or PerplexityService()
        self.xai_service = xai_service or XAIService()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    @traceable(
        run_type="chain",
        name="newspaper_agent",
        tags=["newspaper_agent_runner"],
        metadata={"version": "1.0"},
    )
    async def run(self, symbol: str, report_date: str | None = None) -> NewspaperResult:
        """Execute the full newspaper pipeline for *symbol*.

        Args:
            symbol: Trading pair (e.g. BTCUSDT).
            report_date: Target date in ISO format (YYYY-MM-DD).
                         Defaults to today if not provided.

        Flow:
            1. Convert symbol → asset (BTCUSDT → BTC)
            2. Generate 6 date-specific search queries via LLM
            3. Dispatch all 6 searches in parallel
            4. Aggregate into NewspaperResult
        """
        from datetime import date as _date

        if report_date is None:
            report_date = _date.today().isoformat()

        asset = symbol_to_asset(symbol)
        logger.info(
            {
                "message": "newspaper_start",
                "symbol": symbol,
                "asset": asset,
                "report_date": report_date,
            }
        )

        queries = await self._generate_queries(asset, symbol, report_date)
        source_results, warnings = await self._execute_all_searches(
            queries, asset, report_date
        )
        result = self._aggregate_results(
            symbol, asset, report_date, queries, source_results, warnings
        )

        logger.info(
            {
                "message": "newspaper_done",
                "symbol": symbol,
                "sources_ok": sum(
                    1 for r in source_results if not r.content.startswith("[ERROR]")
                ),
                "sources_err": sum(
                    1 for r in source_results if r.content.startswith("[ERROR]")
                ),
                "response": f"sources={len(source_results)}, warnings={len(result.warnings)}",
                "ai_service": "NewspaperAgent",
            }
        )
        return result

    # ------------------------------------------------------------------
    # Step 1 — Query generation
    # ------------------------------------------------------------------

    async def _generate_queries(
        self, asset: str, symbol: str, report_date: str
    ) -> NewspaperQueries:
        """Use LLM to produce 6 targeted search queries for a specific date."""
        logger.info(
            {
                "message": "newspaper_generating_queries",
                "asset": asset,
                "report_date": report_date,
            }
        )
        return await self.query_service.execute(
            prompt=build_newspaper_query_prompt(asset, symbol, report_date)
        )

    # ------------------------------------------------------------------
    # Step 2 — Parallel search execution
    # ------------------------------------------------------------------

    async def _execute_all_searches(
        self,
        queries: NewspaperQueries,
        asset: str,
        report_date: str,
    ) -> tuple[list[SourceResult], list[str]]:
        """Dispatch 6 searches in parallel — one per tool, 1:1 mapping."""
        warnings: list[str] = []

        results = await asyncio.gather(
            self._search_tavily(queries.macro_economic or "", "macro_economic"),
            self._search_groq_compound(
                queries.regulatory_political or "", "regulatory_political"
            ),
            self._search_openai_web(queries.market_analysis or "", "market_analysis"),
            self._search_perplexity_sonar(
                queries.geopolitical_global or "", "geopolitical_global"
            ),
            # Plan 015 reroute (2026-09-17): xAI has returned 403 (spending limit)
            # since 2026-08-28 and every paper since stored 4/6 sections. Groq
            # Compound gives a structured technical picture; Tavily restricted to
            # social domains over the last day returns same-day X/Reddit posts.
            # The xAI methods stay in the class for when the credit returns.
            self._search_groq_technical(queries.technical_trading or "", "technical_trading"),
            self._search_tavily_social(
                queries.social_pulse or "", "social_pulse", asset, report_date
            ),
            return_exceptions=False,
        )

        source_results: list[SourceResult] = list(results)
        for sr in source_results:
            if (sr.content or "").startswith("[ERROR]"):
                warnings.append(f"{sr.source_name} failed: {sr.content}")

        return source_results, warnings

    # ------------------------------------------------------------------
    # Individual search methods (one per tool)
    # ------------------------------------------------------------------

    async def _search_tavily(self, query: str, category: str) -> SourceResult:
        """Tavily advanced news search — returns full raw article content."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "tavily", "category": category}
            )
            result = await self.tavily_service.search(
                query=query,
                search_depth="advanced",
                topic="news",
                max_results=10,
                include_raw_content="markdown",
                include_answer="basic",
            )
            parts: list[str] = []
            if result.answer:
                parts.append(f"Summary: {result.answer}\n")
            for item in result.results:
                title = item.get("title", "")
                url = item.get("url", "")
                content = item.get("raw_content") or item.get("content", "")
                parts.append(f"--- {title} ---")
                parts.append(f"URL: {url}")
                parts.append(content)
                parts.append("")
            return SourceResult(
                source_name="tavily",
                query_category=category,
                query=query,
                content="\n".join(parts) or "No results found.",
                raw_data=result.raw if hasattr(result, "raw") else None,
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "newspaper_search_failed",
                    "tool": "tavily",
                    "error": str(exc),
                }
            )
            return SourceResult(
                source_name="tavily",
                query_category=category,
                query=query,
                content=f"[ERROR] tavily: {exc}",
            )

    @traceable(
        run_type="tool",
        name="groq_compound",
        tags=["groq_compound_search"],
        metadata={"version": "1.0"},
    )
    async def _search_groq_compound(self, query: str, category: str) -> SourceResult:
        """Groq Compound Mini — autonomous web search + site visit."""
        try:
            logger.info(
                {
                    "message": "newspaper_search",
                    "tool": "groq_compound",
                    "category": category,
                }
            )
            result = await self.groq_service.create_compound_completion(
                user_prompt=query,
                model=GroqModelEnums.COMPOUND_MINI,
            )
            parts: list[str] = [result.content]
            if result.executed_tools:
                parts.append("\n--- Executed Tools ---")
                for tool in result.executed_tools:
                    tool_type = tool.get("type", "unknown")
                    output = tool.get("output", "")
                    parts.append(f"[{tool_type}] {output}")
            return SourceResult(
                source_name="groq_compound",
                query_category=category,
                query=query,
                content="\n".join(parts),
                raw_data={"executed_tools": result.executed_tools},
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "newspaper_search_failed",
                    "tool": "groq_compound",
                    "error": str(exc),
                }
            )
            return SourceResult(
                source_name="groq_compound",
                query_category=category,
                query=query,
                content=f"[ERROR] groq_compound: {exc}",
            )

    @traceable(
        run_type="tool",
        name="openai_web",
        tags=["openai_web_search"],
        metadata={"version": "1.0"},
    )
    async def _search_openai_web(self, query: str, category: str) -> SourceResult:
        """OpenAI Web Search — GPT-5-mini with web_search tool."""
        try:
            logger.info(
                {
                    "message": "newspaper_search",
                    "tool": "openai_web",
                    "category": category,
                }
            )
            result = await self.openai_service.create_web_search_response(
                system_prompt=NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
                user_prompt=query,
                model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
                max_output_tokens=8192,
                include_sources=True,
                reasoning_effort="medium",
                max_tool_calls=2,
            )
            parts: list[str] = [result.text]
            if result.citations:
                parts.append("\n--- Sources ---")
                for cite in result.citations:
                    url = (
                        cite.get("url", "")
                        if isinstance(cite, dict)
                        else getattr(cite, "url", "")
                    )
                    title = (
                        cite.get("title", "")
                        if isinstance(cite, dict)
                        else getattr(cite, "title", "")
                    )
                    parts.append(f"  {title}: {url}")
            return SourceResult(
                source_name="openai_web",
                query_category=category,
                query=query,
                content="\n".join(parts),
                raw_data=(
                    {
                        "citations": [
                            c if isinstance(c, dict) else c.model_dump()
                            for c in result.citations
                        ]
                    }
                    if result.citations
                    else None
                ),
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "newspaper_search_failed",
                    "tool": "openai_web",
                    "error": str(exc),
                }
            )
            return SourceResult(
                source_name="openai_web",
                query_category=category,
                query=query,
                content=f"[ERROR] openai_web: {exc}",
            )

    @traceable(
        run_type="tool",
        name="perplexity_sonar",
        tags=["perplexity_sonar_search"],
        metadata={"version": "1.0"},
    )
    async def _search_perplexity_sonar(self, query: str, category: str) -> SourceResult:
        """Perplexity Sonar — built-in web search via chat completion."""
        try:
            logger.info(
                {
                    "message": "newspaper_search",
                    "tool": "perplexity_sonar",
                    "category": category,
                }
            )
            text = await self.perplexity_service.create_chat_completion(
                system_prompt=NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
                user_prompt=query,
                model=PerplexityModelEnums.SONAR,
                max_tokens=4096,
            )
            return SourceResult(
                source_name="perplexity_sonar",
                query_category=category,
                query=query,
                content=text,
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "newspaper_search_failed",
                    "tool": "perplexity_sonar",
                    "error": str(exc),
                }
            )
            return SourceResult(
                source_name="perplexity_sonar",
                query_category=category,
                query=query,
                content=f"[ERROR] perplexity_sonar: {exc}",
            )

    @traceable(
        run_type="tool",
        name="groq_technical",
        tags=["groq_compound_search", "technical_trading"],
        metadata={"version": "015"},
    )
    async def _search_groq_technical(self, query: str, category: str) -> SourceResult:
        """Groq Compound for the technical picture (levels, RSI, funding, OI, liquidations)."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "groq_technical", "category": category}
            )
            result = await self.groq_service.create_compound_completion(
                user_prompt=(
                    query
                    + "\n\nSearch the web and report today's technical picture for the asset: "
                    "key support and resistance, RSI on the 4h and daily, funding rate, open interest, "
                    "liquidation clusters, notable derivatives positioning. Cite URLs. Facts only."
                ),
                model=GroqModelEnums.COMPOUND,
            )
            parts: list[str] = [result.content]
            if result.executed_tools:
                parts.append("\n--- Executed Tools ---")
                for tool in result.executed_tools:
                    parts.append(f"[{tool.get('type', 'unknown')}] {tool.get('output', '')}")
            return SourceResult(
                source_name="groq_technical",
                query_category=category,
                query=query,
                content="\n".join(parts),
                raw_data={"executed_tools": result.executed_tools},
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "groq_technical", "error": str(exc)}
            )
            return SourceResult(
                source_name="groq_technical",
                query_category=category,
                query=query,
                content=f"[ERROR] groq_technical: {exc}",
            )

    @traceable(
        run_type="tool",
        name="tavily_social",
        tags=["tavily_search", "social_pulse"],
        metadata={"version": "015"},
    )
    async def _search_tavily_social(
        self, query: str, category: str, asset: str, report_date: str
    ) -> SourceResult:
        """Tavily over social domains, last day only: real same-day posts, not commentary."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "tavily_social", "category": category}
            )
            result = await self.tavily_service.search(
                query=query or f"{asset} traders sentiment {report_date}",
                search_depth="advanced",
                topic="general",
                max_results=10,
                time_range="day",
                include_domains=["x.com", "twitter.com", "reddit.com", "stocktwits.com", "bitcointalk.org"],
                include_answer="basic",
            )
            parts: list[str] = []
            if result.answer:
                parts.append(f"Summary: {result.answer}\n")
            for item in result.results:
                parts.append(f"--- {item.get('title', '')} ---")
                parts.append(f"URL: {item.get('url', '')}")
                parts.append(item.get("raw_content") or item.get("content", ""))
                parts.append("")
            return SourceResult(
                source_name="tavily_social",
                query_category=category,
                query=query,
                content="\n".join(parts) or "No results found.",
                raw_data=result.raw if hasattr(result, "raw") else None,
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "tavily_social", "error": str(exc)}
            )
            return SourceResult(
                source_name="tavily_social",
                query_category=category,
                query=query,
                content=f"[ERROR] tavily_social: {exc}",
            )

    @traceable(
        run_type="tool",
        name="xai_web",
        tags=["xai_web_search"],
        metadata={"version": "1.0"},
    )
    async def _search_xai_web(self, query: str, category: str) -> SourceResult:
        """xAI Web Search — Grok 4-1-fast with web_search tool."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "xai_web", "category": category}
            )
            result = await self.xai_service.create_web_search_response(
                system_prompt=NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
                user_prompt=query,
                model=XAIModelEnums.GROK_4_1_FAST_NON_REASONING,
                max_output_tokens=8192,
                max_tool_calls=2,
            )
            parts: list[str] = [result.text]
            if result.citations:
                parts.append("\n--- Sources ---")
                for cite in result.citations:
                    parts.append(f"  {cite.title}: {cite.url}")
            return SourceResult(
                source_name="xai_web",
                query_category=category,
                query=query,
                content="\n".join(parts),
                raw_data=(
                    {"citations": [c.model_dump() for c in result.citations]}
                    if result.citations
                    else None
                ),
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "newspaper_search_failed",
                    "tool": "xai_web",
                    "error": str(exc),
                }
            )
            return SourceResult(
                source_name="xai_web",
                query_category=category,
                query=query,
                content=f"[ERROR] xai_web: {exc}",
            )

    @traceable(
        run_type="tool",
        name="xai_x",
        tags=["xai_x_search"],
        metadata={"version": "1.0"},
    )
    async def _search_xai_x(
        self, query: str, category: str, asset: str, report_date: str
    ) -> SourceResult:
        """xAI X Search — Grok 4-1-fast with x_search tool for Twitter/X posts."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "xai_x", "category": category}
            )
            user_prompt = build_newspaper_x_search_prompt(asset, report_date, query)
            result = await self.xai_service.create_x_search_response(
                system_prompt=NEWSPAPER_X_SEARCH_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                model=XAIModelEnums.GROK_4_1_FAST_NON_REASONING,
                max_output_tokens=12000,
                max_tool_calls=3,
                from_date=report_date,
            )
            parts: list[str] = [result.text]
            if result.citations:
                parts.append("\n--- Tweet Sources ---")
                for cite in result.citations:
                    parts.append(f"  {cite.title}: {cite.url}")
            return SourceResult(
                source_name="xai_x",
                query_category=category,
                query=query,
                content="\n".join(parts),
                raw_data={
                    "citations": (
                        [c.model_dump() for c in result.citations]
                        if result.citations
                        else []
                    ),
                    "tool_calls": (
                        [t.model_dump() for t in result.tool_calls]
                        if result.tool_calls
                        else []
                    ),
                },
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "newspaper_search_failed",
                    "tool": "xai_x",
                    "error": str(exc),
                }
            )
            return SourceResult(
                source_name="xai_x",
                query_category=category,
                query=query,
                content=f"[ERROR] xai_x: {exc}",
            )

    # ------------------------------------------------------------------
    # Step 3 — Aggregation
    # ------------------------------------------------------------------

    @staticmethod
    def _aggregate_results(
        symbol: str,
        asset: str,
        report_date: str,
        queries: NewspaperQueries,
        source_results: list[SourceResult],
        warnings: list[str],
    ) -> NewspaperResult:
        """Build the final NewspaperResult from all collected sources."""
        from datetime import date as _date

        return NewspaperResult(
            symbol=symbol,
            asset=asset,
            report_date=_date.fromisoformat(report_date),
            queries=queries,
            source_results=source_results,
            warnings=warnings,
        )
