"""Pydantic schemas for the NewspaperAgent multi-source search pipeline."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from core.domain.entities import NewsItem

SHORT_QUERY_SECTIONS: tuple[str, ...] = (
    "macro_economic", "regulatory_political", "market_analysis", "geopolitical_global", "technical_trading",
)
MAX_SHORT_QUERIES = 4
MAX_SHORT_QUERY_WORDS = 8
SPLIT_CHUNK_WORDS = 6
_MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december"}


def split_long_query(query: str, n: int = 3, chunk_words: int = SPLIT_CHUNK_WORDS) -> list[str]:
    """Deterministic short queries from a long one: date words dropped, then cut into
    ``chunk_words``-word pieces, at most ``n``. Used when the model gave no short queries.
    TinyFish finds nothing for a 25-word keyword list (2026-10-18 trial)."""
    words = [w for w in (query or "").split()
             if w.lower().strip(",.") not in _MONTHS and not w.strip(",.").isdigit()]
    chunks = [" ".join(words[i:i + chunk_words]) for i in range(0, len(words), chunk_words)]
    return [c for c in chunks if c][:n]


class NewspaperQueries(BaseModel):
    """LLM-generated search queries — one per section, plus short ones for TinyFish.

    Each key is a subject heading with its own search ladder (first usable rung wins;
    ``ai/market/news/newspaper_agent.py`` is the source of truth):
      macro_economic       → Tavily, TinyFish, Keenable, Exa, Claude web search
      regulatory_political → Tavily (week), TinyFish, Keenable, Exa, Claude web search
      market_analysis      → Perplexity agent, Tavily, TinyFish, Keenable, Exa, Claude web search
      geopolitical_global  → Perplexity agent, Tavily, TinyFish, Keenable, Exa
      technical_trading    → Tavily (day), TinyFish, Keenable, Exa, Claude web search
      social_pulse         → Tavily social domains, then Perplexity Sonar

    ``tinyfish_queries`` (2026-10-18) holds two to four short queries (no date) per news
    section for the TinyFish rung. The date goes in TinyFish's date filter instead.
    """

    macro_economic: Optional[str] = None
    regulatory_political: Optional[str] = None
    market_analysis: Optional[str] = None
    geopolitical_global: Optional[str] = None
    technical_trading: Optional[str] = None
    social_pulse: Optional[str] = None
    tinyfish_queries: dict[str, list[str]] = Field(default_factory=dict)

    @field_validator("tinyfish_queries", mode="before")
    @classmethod
    def _clean_short_queries(cls, value: Any) -> dict[str, list[str]]:
        """Keep known sections, short non-empty strings, at most four each. A bad shape is
        dropped, not fatal: the agent then splits the long query itself."""
        if not isinstance(value, dict):
            return {}
        cleaned: dict[str, list[str]] = {}
        for section, queries in value.items():
            if section not in SHORT_QUERY_SECTIONS:
                continue
            items = [queries] if isinstance(queries, str) else queries if isinstance(queries, list) else []
            short = [" ".join(str(q).split()[:MAX_SHORT_QUERY_WORDS]) for q in items if str(q).strip()]
            if short:
                cleaned[section] = short[:MAX_SHORT_QUERIES]
        return cleaned

    def short_queries(self, section: str) -> list[str]:
        """The model's short queries for ``section``, else the long query split into pieces."""
        return self.tinyfish_queries.get(section) or split_long_query(getattr(self, section, None) or "")


class SourceResult(BaseModel):
    """Result from a single search tool execution."""

    source_name: Optional[str] = None
    query_category: Optional[str] = None
    query: Optional[str] = None
    content: Optional[str] = None
    raw_data: Any = None
    # The rungs this section fell through before ``source_name`` served it (2026-10-18).
    rungs_tried: list[str] = Field(default_factory=list)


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
