"""Pydantic schemas for the newspaper's searches: one page per search, and an edition's raw record."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.market.models import NewsItem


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
    """An edition's raw record: its queries, every search page and the warnings."""

    symbol: Optional[str] = None
    asset: Optional[str] = None
    report_date: Optional[date] = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    queries: dict = Field(default_factory=dict)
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
