"""Pydantic schemas for the NewspaperAgent multi-source search pipeline."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from core.domain.entities import NewsItem


class NewspaperQueries(BaseModel):
    """LLM-generated search queries — one per search tool, 1:1 mapping.

    Each key is a subject heading that maps directly to a dedicated search tool:
      macro_economic      → Tavily (advanced news search)
      regulatory_political → Groq Compound Mini (autonomous web search)
      market_analysis      → OpenAI Web Search (GPT-5-mini)
      geopolitical_global  → Perplexity Sonar (built-in web search)
      technical_trading    → xAI Web Search (Grok fast)
      social_pulse         → xAI X Search (Grok fast + X/Twitter)
    """

    macro_economic: Optional[str] = None
    regulatory_political: Optional[str] = None
    market_analysis: Optional[str] = None
    geopolitical_global: Optional[str] = None
    technical_trading: Optional[str] = None
    social_pulse: Optional[str] = None


class SourceResult(BaseModel):
    """Result from a single search tool execution."""

    source_name: Optional[str] = None
    query_category: Optional[str] = None
    query: Optional[str] = None
    content: Optional[str] = None
    raw_data: Any = None


class NewspaperResult(BaseModel):
    """Aggregated output of the NewspaperAgent — all search results combined."""

    symbol: Optional[str] = None
    asset: Optional[str] = None
    report_date: Optional[date] = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    queries: Optional[NewspaperQueries] = None
    source_results: list[SourceResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    def to_plain_text(self) -> str:
        """Format all results grouped by source with === separators.

        Returns the full content from every source — no truncation.
        """
        parts: list[str] = []
        for result in self.source_results:
            source = (result.source_name or "UNKNOWN").upper()
            category = result.query_category or "unknown"
            header = f"=== {source} [{category}] ==="
            parts.append(header)
            parts.append(f"Query: {result.query or ''}")
            parts.append("")
            parts.append(result.content or "")
            parts.append("")
        return "\n".join(parts)

    def to_news_items(self) -> list[NewsItem]:
        """Convert each source result into a NewsItem for downstream compatibility."""
        target_date = self.report_date or date.today()
        items: list[NewsItem] = []
        for result in self.source_results:
            source = (result.source_name or "UNKNOWN").upper()
            category = result.query_category or "unknown"
            content = result.content or ""
            items.append(
                NewsItem(
                    date=target_date,
                    content=f"[{source} — {category}]\n{content}",
                )
            )
        return items
