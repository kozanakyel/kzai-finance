"""NewspaperAgent — multi-source parallel search aggregator.

Takes a single symbol (e.g. BTCUSDT), generates 6 search queries via LLM,
dispatches each query to a dedicated search tool in parallel, and aggregates
all results into a NewspaperResult with full untruncated content.

Each section is a ladder: the rungs run in order and the first usable answer wins
(``_ladder``). Since 2026-10-18 (plan: docs/notes/2026-10-18-treg-evaluation.md) the
fallback rungs after Tavily/Perplexity go through Treg (``infra/services/treg_service.py``):
TinyFish with the section's short queries (free, our key), then Keenable, then Exa.

    macro_economic       → Tavily advanced → TinyFish → Keenable → Exa → Claude web search
    regulatory_political → Tavily news/week → TinyFish → Keenable → Exa → Claude web search
                           (was Groq Compound Mini until 2026-09-22)
    technical_trading    → Tavily news/day → TinyFish → Keenable → Exa → Claude web search
                           (was Groq Compound until 2026-09-22; xAI Web until 2026-09-17)
    market_analysis      → Perplexity Agent `low` → Tavily news/day → TinyFish → Keenable → Exa
                           → Claude web search
    geopolitical_global  → Perplexity Agent `fast` → Tavily news/day → TinyFish → Keenable → Exa
    social_pulse         → two pages (2026-10-18): Tavily social domains/day, and X posts of the
                           day (TikHub → AnyAPI via Treg). Perplexity social/day is fetched only
                           when both are unusable. (was xAI X until 2026-09-17)

A Treg rung counts only articles dated inside the section's window (two days, a week for
regulatory) and needs ``TREG_MIN_ITEMS`` of them. The rungs a section fell through are kept
in ``SourceResult.rungs_tried``; ``source_name`` is the rung that served it.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timedelta, timezone
from typing import Awaitable, Callable, Optional

from langsmith import traceable

from ai.schemas.crypto.newspaper_response import (
    NewspaperQueries,
    NewspaperResult,
    SourceResult,
    split_long_query,
)
from ai.prompts.crypto.newspaper_query_prompt import build_newspaper_query_prompt
from ai.prompts.crypto.newspaper_search_prompt import (
    NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
    NEWSPAPER_X_SEARCH_SYSTEM_PROMPT,
    build_newspaper_x_search_prompt,
)
from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.services.crypto.newspaper_query_service import NewspaperQueryService
from core.llm.enums import (
    OpenAIModelEnums,
    PerplexityModelEnums,
    XAIModelEnums,
)
from infra.libs.logger import get_logger
from infra.libs.tracing import report_llm_usage
from infra.llm.openai_service import OpenAIService
from infra.llm.perplexity_service import PerplexityService
from infra.llm.xai_service import XAIService
from infra.services.tavily_service import TavilyService
from infra.services.treg_service import TregItem, TregSearch, TregService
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
        openai_service: OpenAIService | None = None,
        perplexity_service: PerplexityService | None = None,
        xai_service: XAIService | None = None,
        web_search_config: LLMModelServiceConfig | None = None,
        treg_service: TregService | None = None,
    ) -> None:
        self.query_service = query_service or NewspaperQueryService()
        # Fallback rungs after Tavily/Perplexity (2026-10-18): TinyFish, Keenable, Exa via Treg.
        self.treg_service = treg_service or TregService()
        self.tavily_service = tavily_service or TavilyService()
        self._openai_service = openai_service
        self.perplexity_service = perplexity_service or PerplexityService()
        self.xai_service = xai_service or XAIService()
        # The web-search fallback (Claude since 2026-10-18); see AI_SETTINGS.
        self.web_search_config = web_search_config or AI_SETTINGS.NEWSPAPER_WEB_SEARCH_CONFIG

    @property
    def openai_service(self) -> OpenAIService:
        """Built on first use: no route calls OpenAI since 2026-10-18 (``_search_openai_web``
        is kept), and the OpenAI client refuses to start without a key."""
        if self._openai_service is None:
            self._openai_service = OpenAIService()
        return self._openai_service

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

        def short(section: str) -> list[str]:
            return queries.short_queries(section)

        results = await asyncio.gather(
            self._search_macro(
                queries.macro_economic or "", "macro_economic", report_date, short("macro_economic")
            ),
            self._search_regulatory(
                queries.regulatory_political or "", "regulatory_political",
                report_date, short("regulatory_political"),
            ),
            self._search_market(
                queries.market_analysis or "", "market_analysis", report_date, short("market_analysis")
            ),
            self._search_geopolitical(
                queries.geopolitical_global or "", "geopolitical_global",
                report_date, short("geopolitical_global"),
            ),
            # Plan 015 reroute (2026-09-17): xAI has returned 403 (spending limit)
            # since 2026-08-28 and every paper since stored 4/6 sections. Tavily
            # restricted to social domains over the last day returns same-day
            # X/Reddit posts. The xAI methods stay in the class for when the credit
            # returns. (Groq's compound methods were removed with the provider, 2026-10-08.)
            self._search_technical(
                queries.technical_trading or "", "technical_trading",
                report_date, short("technical_trading"),
            ),
            self._search_social_pages(
                queries.social_pulse or "", "social_pulse", asset, report_date
            ),
            return_exceptions=False,
        )

        # The social section returns two pages (Tavily social and X), so a paper has 7 sources.
        source_results: list[SourceResult] = []
        for item in results:
            source_results.extend(item if isinstance(item, list) else [item])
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
        name="claude_web",
        tags=["claude_web_search"],
        metadata={"version": "1.0"},
    )
    async def _search_claude_web(self, query: str, category: str) -> SourceResult:
        """Claude with Anthropic's web search tool — the fallback route since 2026-10-18."""
        cfg = self.web_search_config
        try:
            logger.info({"message": "newspaper_search", "tool": "claude_web", "category": category})
            result = await cfg.service.create_web_search_response(
                system_prompt=cfg.system_prompt,
                user_prompt=query,
                model=cfg.model,
                max_tokens=cfg.max_tokens,
                max_uses=AI_SETTINGS.NEWSPAPER_WEB_SEARCH_MAX_USES,
                tool_type=AI_SETTINGS.NEWSPAPER_WEB_SEARCH_TOOL,
                reasoning_effort=cfg.reasoning_effort,
            )
            report_llm_usage(cfg.service, cfg.model)
            parts: list[str] = [result.text]
            if result.citations:
                parts.append("\n--- Sources ---")
                parts += [f"  {c.get('title', '')}: {c.get('url', '')}" for c in result.citations]
            return SourceResult(
                source_name="claude_web",
                query_category=category,
                query=query,
                content="\n".join(parts),
                raw_data={"citations": result.citations, "n_searches": result.n_searches},
            )
        except Exception as exc:
            logger.warning({"message": "newspaper_search_failed", "tool": "claude_web", "error": str(exc)})
            return SourceResult(
                source_name="claude_web",
                query_category=category,
                query=query,
                content=f"[ERROR] claude_web: {exc}",
            )

    @traceable(
        run_type="tool",
        name="openai_web",
        tags=["openai_web_search"],
        metadata={"version": "1.0"},
    )
    async def _search_openai_web(self, query: str, category: str) -> SourceResult:
        """OpenAI Web Search — GPT-5-mini with web_search tool. Not routed since 2026-10-18 (kept)."""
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
            # Agent API (Sonar chat completions retire 2026-09-27). `fast` is one
            # search step on the same cost band as sonar; sources are appended.
            result = await self.perplexity_service.create_agent_response(
                user_prompt=query,
                instructions=NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
                preset="fast",
                max_output_tokens=1500,
                search_recency_filter="day",
            )
            content = result.text
            if result.results:
                content += "\n\n--- Sources ---\n" + result.sources_block()
            return SourceResult(
                source_name="perplexity_sonar",
                query_category=category,
                query=query,
                content=content,
                raw_data={"model": result.model, "n_results": len(result.results), "cost_usd": result.cost_usd},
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

    # ------------------------------------------------------------------
    # Fallback pairs (plan 015, 2026-09-17). A section that comes back empty or
    # errored from its primary tool is retried once on a second tool before it
    # is allowed to be null. xAI failed silently for three weeks and every paper
    # stored 4/6 sections; a null section is a real cost to the people who read
    # it, so two independent routes per fragile section is the rule now.
    # ------------------------------------------------------------------

    SOCIAL_DOMAINS = [
        "x.com", "twitter.com", "reddit.com", "stocktwits.com",
        "bitcointalk.org", "youtube.com", "tradingview.com",
    ]
    MIN_SOCIAL_RESULTS = 3

    # OpenAI web search sometimes answers the request instead of the question:
    # "I can do this, but I need to pull live data first ... please confirm the
    # scopes" (stored 2026-09-17 and 2026-09-21, 2.7-2.9 KB each, no data). It
    # clears the length check, so the opening lines are matched against these.
    # "I started pulling ... but hit my call limit" (09-16, 09-18) is NOT in the
    # list: those answers carry a partial data table and the digest used them.
    META_ANSWER_MARKERS = (
        "i can do this, but",
        "i can get all of that",
        "before i fetch",
        "please confirm",
        "i've hit the tool limit",
        "i\u2019ve hit the tool limit",
        "i can't fetch",
        "i can\u2019t fetch",
    )

    @classmethod
    def _is_meta_answer(cls, content: str) -> bool:
        head = content[:600].lower()
        return any(marker in head for marker in cls.META_ANSWER_MARKERS)

    @classmethod
    def _is_usable(cls, result: SourceResult, min_chars: int = 200) -> bool:
        content = (result.content or "").strip()
        if content.startswith("[ERROR]") or content == "No results found.":
            return False
        if cls._is_meta_answer(content):
            return False
        return len(content) >= min_chars

    # ------------------------------------------------------------------
    # Search ladders (2026-10-18). A section runs its rungs in order and keeps the
    # first usable answer; when none is usable it keeps the longest, as before.
    # ------------------------------------------------------------------

    TREG_MIN_ITEMS = 3          # dated articles inside the window a Treg rung needs
    TREG_MAX_ITEMS = 10
    TREG_ITEM_CHARS = 6000
    WINDOW_DAYS = {"regulatory_political": 7}   # days back from the paper date, inclusive; default 2

    Rung = tuple[str, Callable[[], Awaitable[SourceResult]]]

    async def _ladder(self, category: str, rungs: list["NewspaperAgent.Rung"]) -> SourceResult:
        """First usable rung wins. Every unusable rung before it is named in the content
        prefix (``[primary X unusable: ...]``, then ``[fallback Y unusable: ...]``) and in
        ``rungs_tried``."""
        failed: list[SourceResult] = []
        for name, run in rungs:
            try:
                result = await run()
            except Exception as exc:  # noqa: BLE001 - a rung never sinks the section
                result = SourceResult(source_name=name, query_category=category, content=f"[ERROR] {name}: {exc}")
            if self._is_usable(result):
                if failed:
                    notes = [
                        f"[{'primary' if i == 0 else 'fallback'} {f.source_name} unusable: {(f.content or '')[:120]}]"
                        for i, f in enumerate(failed)
                    ]
                    result.content = "\n".join(notes) + "\n" + (result.content or "")
                    result.rungs_tried = [f.source_name or "" for f in failed]
                return result
            logger.warning(
                {"message": "newspaper_fallback", "category": category,
                 "rung": result.source_name, "reason": (result.content or "")[:160]}
            )
            failed.append(result)
        best = max(failed, key=lambda r: len(r.content or ""))
        best.rungs_tried = [f.source_name or "" for f in failed if f is not best]
        return best

    def _window(self, category: str, report_date: Optional[str]) -> tuple[date, date]:
        end = date.fromisoformat(report_date) if report_date else datetime.now(timezone.utc).date()
        return end - timedelta(days=self.WINDOW_DAYS.get(category, 2) - 1), end

    def _treg_rungs(
        self, query: str, category: str, report_date: Optional[str], short: Optional[list[str]],
    ) -> list["NewspaperAgent.Rung"]:
        """TinyFish (short queries, free), then Keenable and Exa (long query) through Treg."""
        start, end = self._window(category, report_date)
        short = short or split_long_query(query)
        return [
            ("tinyfish", lambda: self._search_tinyfish(short, category, start, end)),
            ("keenable", lambda: self._search_treg_news("keenable", query, category, start, end)),
            ("exa", lambda: self._search_treg_news("exa", query, category, start, end)),
        ]

    def _treg_source(
        self, provider: str, category: str, query: str, searches: list[TregSearch], start: date, end: date,
    ) -> SourceResult:
        """Articles dated inside the window, newest first, one per URL, as a source page."""
        seen: dict[str, TregItem] = {}
        for found in searches:
            for item in found.in_window(start, end):
                key = item.url.rstrip("/") or item.title
                if key and key not in seen:
                    seen[key] = item
        items = sorted(seen.values(), key=lambda i: i.published_at, reverse=True)[: self.TREG_MAX_ITEMS]
        raw = {
            "n_results": len(items),
            "n_returned": sum(len(f.items) for f in searches),
            "status": [f.call.status_code for f in searches],
            "treg_cost_usd": round(sum(f.call.cost_usd for f in searches), 6),
            "window": [start.isoformat(), end.isoformat()],
        }
        errors = [f"{f.call.status_code} {f.call.error}" for f in searches if not f.ok]
        if len(items) < self.TREG_MIN_ITEMS:
            reason = "; ".join(errors) if errors and not items else (
                f"{len(items)} articles dated {start}..{end}, need {self.TREG_MIN_ITEMS}")
            return SourceResult(source_name=provider, query_category=category, query=query,
                                content=f"[ERROR] {provider}: {reason}" if errors and not items else "No results found.",
                                raw_data={**raw, "reason": reason})
        parts: list[str] = []
        for item in items:
            parts.append(f"--- {item.title} ---")
            parts.append(f"URL: {item.url}")
            parts.append(f"Published: {item.published_at.isoformat()}")
            parts.append((item.text or item.snippet)[: self.TREG_ITEM_CHARS])
            parts.append("")
        return SourceResult(source_name=provider, query_category=category, query=query,
                            content="\n".join(parts), raw_data=raw)

    @traceable(run_type="tool", name="treg_tinyfish", tags=["treg", "tinyfish"], metadata={"version": "1.0"})
    async def _search_tinyfish(self, queries: list[str], category: str, start: date, end: date) -> SourceResult:
        """TinyFish news, one call per short query in parallel, article text attached."""
        joined = " | ".join(queries)
        if not queries:
            return SourceResult(source_name="tinyfish", query_category=category, query="",
                                content="[ERROR] tinyfish: no short queries")
        try:
            logger.info({"message": "newspaper_search", "tool": "tinyfish", "category": category, "n_queries": len(queries)})
            searches = await asyncio.gather(*[
                self.treg_service.news_search("tinyfish", q, start, end, full_text=True) for q in queries
            ])
            result = self._treg_source("tinyfish", category, joined, list(searches), start, end)
            result.raw_data = {**(result.raw_data or {}), "queries": queries}
            return result
        except Exception as exc:  # noqa: BLE001
            logger.warning({"message": "newspaper_search_failed", "tool": "tinyfish", "error": str(exc)})
            return SourceResult(source_name="tinyfish", query_category=category, query=joined,
                                content=f"[ERROR] tinyfish: {exc}")

    @traceable(run_type="tool", name="treg_news", tags=["treg"], metadata={"version": "1.0"})
    async def _search_treg_news(
        self, provider: str, query: str, category: str, start: date, end: date,
    ) -> SourceResult:
        """Keenable or Exa news through Treg, on the long query."""
        try:
            logger.info({"message": "newspaper_search", "tool": provider, "category": category})
            found = await self.treg_service.news_search(provider, query, start, end, full_text=True)  # type: ignore[arg-type]
            return self._treg_source(provider, category, query, [found], start, end)
        except Exception as exc:  # noqa: BLE001
            logger.warning({"message": "newspaper_search_failed", "tool": provider, "error": str(exc)})
            return SourceResult(source_name=provider, query_category=category, query=query,
                                content=f"[ERROR] {provider}: {exc}")

    async def _search_macro(
        self, query: str, category: str, report_date: Optional[str] = None, short: Optional[list[str]] = None,
    ) -> SourceResult:
        """macro_economic: Tavily advanced news, then TinyFish, Keenable, Exa, Claude web search."""
        return await self._ladder(category, [
            ("tavily", lambda: self._search_tavily(query, category)),
            *self._treg_rungs(query, category, report_date, short),
            ("claude_web", lambda: self._search_claude_web(query, category)),
        ])

    # X page for social_pulse (2026-10-18, stage 3 trial: on 4 of 10 stored days the social
    # digest was empty although the Tavily page existed; with the X page every day had one,
    # and 34 of its 38 numbers came from X). Top posts of the report's UTC day, one floor of
    # engagement, at most two posts per author (one account held 18 of 50 in the trial).
    X_ASSET_TERMS = {
        "BTC": "bitcoin OR btc OR #bitcoin",
        "ETH": "ethereum OR eth OR #ethereum",
        "SOL": "solana OR sol OR #solana",
        "PAXG": "paxg OR #paxg OR \"tokenized gold\"",
    }
    X_MIN_FAVES = 100
    X_MIN_POSTS = 3
    X_MAX_POSTS = 20
    X_POSTS_PER_AUTHOR = 2
    X_PROVIDERS = ("tikhub", "anyapi")

    def _x_query(self, asset: str) -> str:
        terms = self.X_ASSET_TERMS.get(asset.upper(), f"{asset.lower()} OR ${asset.upper()}")
        return f"({terms}) lang:en min_faves:{self.X_MIN_FAVES} -giveaway"

    @traceable(run_type="tool", name="x_social", tags=["treg", "x", "social_pulse"], metadata={"version": "1.0"})
    async def _search_x_social(self, category: str, asset: str, report_date: Optional[str]) -> SourceResult:
        """The day's top X posts about the asset, TikHub first, then AnyAPI, through Treg."""
        day = date.fromisoformat(report_date) if report_date else datetime.now(timezone.utc).date()
        query = self._x_query(asset)
        tried: list[str] = []
        status: list[int] = []
        cost = 0.0
        for provider in self.X_PROVIDERS:
            try:
                found = await self.treg_service.x_search(
                    query, day, day + timedelta(days=1), provider=provider, ranking="Top")
            except Exception as exc:  # noqa: BLE001
                logger.warning({"message": "newspaper_search_failed", "tool": f"x_{provider}", "error": str(exc)})
                tried.append(provider)
                continue
            status.append(found.call.status_code)
            cost += found.call.cost_usd
            posts = self._x_posts(found.in_window(day, day))
            if found.ok and len(posts) >= self.X_MIN_POSTS:
                return SourceResult(
                    source_name=f"x_{provider}", query_category=category, query=query,
                    content=self._x_page(posts), rungs_tried=tried,
                    raw_data={"n_results": len(posts), "n_returned": len(found.items), "status": status,
                              "treg_cost_usd": round(cost, 6), "day": day.isoformat()},
                )
            logger.warning({"message": "newspaper_fallback", "category": category, "rung": f"x_{provider}",
                            "reason": found.call.error or f"{len(posts)} posts dated {day}"})
            tried.append(provider)
        return SourceResult(
            source_name="x_social", query_category=category, query=query, rungs_tried=tried,
            content=f"[ERROR] x_social: fewer than {self.X_MIN_POSTS} posts dated {day} from {', '.join(tried)}",
            raw_data={"status": status, "treg_cost_usd": round(cost, 6), "day": day.isoformat()},
        )

    def _x_posts(self, items: list[TregItem]) -> list[TregItem]:
        """Most liked first, at most two per author, at most ``X_MAX_POSTS``."""
        per_author: dict[str, int] = {}
        kept: list[TregItem] = []
        for item in sorted(items, key=lambda i: i.metrics.get("likes", 0), reverse=True):
            author = (item.author or "").lower()
            if per_author.get(author, 0) >= self.X_POSTS_PER_AUTHOR:
                continue
            per_author[author] = per_author.get(author, 0) + 1
            kept.append(item)
            if len(kept) >= self.X_MAX_POSTS:
                break
        return kept

    @staticmethod
    def _x_page(posts: list[TregItem]) -> str:
        parts: list[str] = []
        for post in posts:
            m = post.metrics
            when = post.published_at.strftime("%Y-%m-%d %H:%M UTC") if post.published_at else "undated"
            parts.append(f"--- @{post.author} · {m.get('followers', 0)} followers · {m.get('likes', 0)} likes "
                         f"· {m.get('reposts', 0)} reposts · {when} ---")
            parts.append(" ".join(post.snippet.split()))
            parts.append(f"URL: {post.url}")
            parts.append("")
        return "\n".join(parts)

    async def _search_social_pages(
        self, query: str, category: str, asset: str, report_date: str
    ) -> list[SourceResult]:
        """social_pulse: the Tavily social page and the X page, both kept for the digest.

        Perplexity social is fetched only when both pages are unusable; it then takes the
        Tavily page's place. The X page is always returned, as an [ERROR] source when it
        failed, so the paper's warnings and source count show it.
        """
        tavily, x_page = await asyncio.gather(
            self._search_tavily_social(query, category, asset, report_date),
            self._search_x_social(category, asset, report_date),
        )
        n_results = (tavily.raw_data or {}).get("n_results", 0) if isinstance(tavily.raw_data, dict) else 0
        tavily_ok = self._is_usable(tavily) and n_results >= self.MIN_SOCIAL_RESULTS
        if tavily_ok or self._is_usable(x_page):
            return [tavily, x_page]
        logger.warning(
            {"message": "newspaper_fallback", "category": category,
             "primary": tavily.source_name, "reason": (tavily.content or "")[:160]}
        )
        secondary = await self._search_perplexity_social(query, category, asset, report_date)
        if self._is_usable(secondary):
            secondary.content = (
                f"[primary {tavily.source_name} unusable: {(tavily.content or '')[:120]}]\n"
                + secondary.content
            )
            secondary.rungs_tried = [tavily.source_name or "tavily_social"]
            return [secondary, x_page]
        best = tavily if len(tavily.content or "") >= len(secondary.content or "") else secondary
        return [best, x_page]

    async def _search_market(
        self, query: str, category: str, report_date: Optional[str] = None, short: Optional[list[str]] = None,
    ) -> SourceResult:
        """market_analysis: Perplexity agent `low` (ETF flows, on-chain, derivatives), then Tavily
        news over the day, TinyFish, Keenable, Exa, and Claude web search last.

        OpenAI web search returned a meta-answer ("I can get all of that...") on
        2026-09-17 instead of the flows; the agent `low` preset pulled 30-45
        dated sources in the same test.
        """
        return await self._ladder(category, [
            ("perplexity_market", lambda: self._search_perplexity_market(query, category)),
            ("tavily_market", lambda: self._search_tavily_day(query, category, "tavily_market")),
            *self._treg_rungs(query, category, report_date, short),
            ("claude_web", lambda: self._search_claude_web(query, category)),
        ])

    @traceable(
        run_type="tool",
        name="perplexity_market",
        tags=["perplexity_search", "market_analysis"],
        metadata={"version": "015"},
    )
    async def _search_perplexity_market(self, query: str, category: str) -> SourceResult:
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "perplexity_market", "category": category}
            )
            result = await self.perplexity_service.create_agent_response(
                user_prompt=query,
                instructions=NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
                preset="low",
                max_output_tokens=1500,
                search_recency_filter="day",
            )
            content = result.text
            if result.results:
                content += "\n\n--- Sources ---\n" + result.sources_block()
            return SourceResult(
                source_name="perplexity_market",
                query_category=category,
                query=query,
                content=content,
                raw_data={"model": result.model, "n_results": len(result.results), "cost_usd": result.cost_usd},
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "perplexity_market", "error": str(exc)}
            )
            return SourceResult(
                source_name="perplexity_market",
                query_category=category,
                query=query,
                content=f"[ERROR] perplexity_market: {exc}",
            )

    async def _search_regulatory(
        self, query: str, category: str, report_date: Optional[str] = None, short: Optional[list[str]] = None,
    ) -> SourceResult:
        """regulatory_political: Tavily news over the week, then TinyFish, Keenable, Exa, Claude web search.

        Groq Compound Mini was the single route until 2026-09-22, when Groq
        withdrew both compound systems from the account (404 "does not exist or
        you do not have access") and the section dropped out of that day's paper
        exactly as geopolitical_global had on 09-20. A week window, not a day:
        an SEC/CFTC docket or a bill moves on weekdays and the crowd still reads
        it on a Sunday. Tavily stays first: in the 10-day trial it carried 0.81 of
        the digest's numbers against 0.31 for the best Treg rung.
        """
        return await self._ladder(category, [
            ("tavily_regulatory", lambda: self._search_tavily_regulatory(query, category)),
            *self._treg_rungs(query, category, report_date, short),
            ("claude_web", lambda: self._search_claude_web(query, category)),
        ])

    @traceable(
        run_type="tool",
        name="tavily_regulatory",
        tags=["tavily_search", "regulatory_political"],
        metadata={"version": "018"},
    )
    async def _search_tavily_regulatory(self, query: str, category: str) -> SourceResult:
        """Tavily news search over the last week for the regulatory picture."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "tavily_regulatory", "category": category}
            )
            result = await self.tavily_service.search(
                query=query,
                search_depth="advanced",
                topic="news",
                max_results=10,
                time_range="week",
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
                source_name="tavily_regulatory",
                query_category=category,
                query=query,
                content="\n".join(parts) or "No results found.",
                raw_data={"n_results": len(result.results)},
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "tavily_regulatory", "error": str(exc)}
            )
            return SourceResult(
                source_name="tavily_regulatory",
                query_category=category,
                query=query,
                content=f"[ERROR] tavily_regulatory: {exc}",
            )

    async def _search_geopolitical(
        self, query: str, category: str, report_date: Optional[str] = None, short: Optional[list[str]] = None,
    ) -> SourceResult:
        """geopolitical_global: Perplexity agent `fast`, then Tavily news over the last day,
        TinyFish, Keenable and Exa.

        The only section without a second route until 2026-09-21; the 09-20
        paper lost it to a single Perplexity 429.
        """
        return await self._ladder(category, [
            ("perplexity_sonar", lambda: self._search_perplexity_sonar(query, category)),
            ("tavily_geo", lambda: self._search_tavily_geo(query, category)),
            *self._treg_rungs(query, category, report_date, short),
        ])

    async def _search_tavily_day(self, query: str, category: str, source_name: str) -> SourceResult:
        """Tavily advanced news over the last day, as a rung for any section."""
        try:
            logger.info({"message": "newspaper_search", "tool": source_name, "category": category})
            result = await self.tavily_service.search(
                query=query, search_depth="advanced", topic="news", max_results=8,
                time_range="day", include_answer="basic",
            )
            parts: list[str] = []
            if result.answer:
                parts.append(f"Summary: {result.answer}\n")
            for item in result.results:
                parts.append(f"--- {item.get('title', '')} ---")
                parts.append(f"URL: {item.get('url', '')}")
                parts.append(item.get("raw_content") or item.get("content", ""))
                parts.append("")
            return SourceResult(source_name=source_name, query_category=category, query=query,
                                content="\n".join(parts) or "No results found.",
                                raw_data={"n_results": len(result.results)})
        except Exception as exc:  # noqa: BLE001
            logger.warning({"message": "newspaper_search_failed", "tool": source_name, "error": str(exc)})
            return SourceResult(source_name=source_name, query_category=category, query=query,
                                content=f"[ERROR] {source_name}: {exc}")

    async def _search_tavily_geo(self, query: str, category: str) -> SourceResult:
        """Tavily news search over the last day for the geopolitical picture."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "tavily_geo", "category": category}
            )
            result = await self.tavily_service.search(
                query=query,
                search_depth="advanced",
                topic="news",
                max_results=8,
                time_range="day",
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
                source_name="tavily_geo",
                query_category=category,
                query=query,
                content="\n".join(parts) or "No results found.",
                raw_data={"n_results": len(result.results)},
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "tavily_geo", "error": str(exc)}
            )
            return SourceResult(
                source_name="tavily_geo",
                query_category=category,
                query=query,
                content=f"[ERROR] tavily_geo: {exc}",
            )

    async def _search_technical(
        self, query: str, category: str, report_date: Optional[str] = None, short: Optional[list[str]] = None,
    ) -> SourceResult:
        """technical_trading: Tavily news over the last day, then TinyFish, Keenable, Exa, Claude web search.

        Groq Compound led this pair until 2026-09-22; with the compound systems
        withdrawn it is a guaranteed 404 that only delays the section, so the
        Tavily leg is promoted and web search becomes the last route (OpenAI until
        2026-10-18, Claude since).
        """
        return await self._ladder(category, [
            ("tavily_technical", lambda: self._search_tavily_technical(query, category)),
            *self._treg_rungs(query, category, report_date, short),
            ("claude_web", lambda: self._search_claude_web(query, category)),
        ])

    @traceable(
        run_type="tool",
        name="perplexity_social",
        tags=["perplexity_search", "social_pulse"],
        metadata={"version": "015"},
    )
    async def _search_perplexity_social(
        self, query: str, category: str, asset: str, report_date: str
    ) -> SourceResult:
        """Perplexity Sonar restricted to social and community domains, last day."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "perplexity_social", "category": category}
            )
            # Agent API `low` (5 search steps) reached reddit, stocktwits and x.com
            # posts in the 2026-09-17 test where `fast` mostly returned news sites.
            result = await self.perplexity_service.create_agent_response(
                user_prompt=query or f"What are {asset} traders saying on social media on {report_date}?",
                instructions=(
                    "You report what retail crypto traders are saying on X/Twitter, Reddit, "
                    "StockTwits, YouTube and TradingView in the last 24 hours. Report the dominant "
                    "mood, the most repeated claims, notable calls, and quote or paraphrase actual "
                    "posts with their sources. Facts and quotes only, no advice, 200-300 words."
                ),
                preset="low",
                max_output_tokens=1200,
                search_recency_filter="day",
                search_domain_filter=self.SOCIAL_DOMAINS,
            )
            content = result.text
            if result.results:
                content += "\n\n--- Sources ---\n" + result.sources_block()
            return SourceResult(
                source_name="perplexity_social",
                query_category=category,
                query=query,
                content=content,
                raw_data={"model": result.model, "n_results": len(result.results), "cost_usd": result.cost_usd},
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "perplexity_social", "error": str(exc)}
            )
            return SourceResult(
                source_name="perplexity_social",
                query_category=category,
                query=query,
                content=f"[ERROR] perplexity_social: {exc}",
            )

    @traceable(
        run_type="tool",
        name="tavily_technical",
        tags=["tavily_search", "technical_trading"],
        metadata={"version": "015"},
    )
    async def _search_tavily_technical(self, query: str, category: str) -> SourceResult:
        """Tavily news search over the last day for the technical picture."""
        try:
            logger.info(
                {"message": "newspaper_search", "tool": "tavily_technical", "category": category}
            )
            result = await self.tavily_service.search(
                query=query,
                search_depth="advanced",
                topic="news",
                max_results=8,
                time_range="day",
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
                source_name="tavily_technical",
                query_category=category,
                query=query,
                content="\n".join(parts) or "No results found.",
                raw_data={"n_results": len(result.results)},
            )
        except Exception as exc:
            logger.warning(
                {"message": "newspaper_search_failed", "tool": "tavily_technical", "error": str(exc)}
            )
            return SourceResult(
                source_name="tavily_technical",
                query_category=category,
                query=query,
                content=f"[ERROR] tavily_technical: {exc}",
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
                include_domains=self.SOCIAL_DOMAINS,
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
                raw_data={"n_results": len(result.results)},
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
