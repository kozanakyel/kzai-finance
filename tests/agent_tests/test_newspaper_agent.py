"""Real-world integration test for NewspaperAgent — BTCUSDT.

Calls all 6 search tools against live APIs and writes the full result
to a text file in this test directory for inspection.

Run:
    pytest tests/agent_tests/test_newspaper_agent.py -s -v
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

import pytest

from ai.agents.newspaper_agent import NewspaperAgent
from ai.schemas.crypto.newspaper_response import NewspaperResult, SourceResult

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent
OUTPUT_FILE = OUTPUT_DIR / "newspaper_btcusdt_result_daily.txt"


def _require_api_keys():
    """Skip if essential API keys are missing."""
    from core.config.settings import settings

    missing: list[str] = []
    if not (os.getenv("OPENAI_API_KEY", "").strip() or settings.openai_api_key.strip()):
        missing.append("OPENAI_API_KEY")
    if not (os.getenv("TAVILY_API_KEY", "").strip() or settings.tavily_api_key.strip()):
        missing.append("TAVILY_API_KEY")
    if missing:
        pytest.skip(f"Required API keys missing: {', '.join(missing)}")


@pytest.mark.asyncio
async def test_newspaper_agent_btcusdt_real():
    """Run NewspaperAgent for BTCUSDT and write full results to a text file."""
    _require_api_keys()

    from datetime import date

    report_date = date.today().isoformat()

    agent = NewspaperAgent()
    result: NewspaperResult = await agent.run("BTCUSDT", report_date="2026-03-25")

    # ── Basic assertions ──────────────────────────────────────────────
    assert isinstance(result, NewspaperResult)
    assert result.symbol == "BTCUSDT"
    assert result.asset == "BTC"
    assert result.queries is not None
    assert (
        len(result.source_results) == 6
    ), f"Expected 6 source results, got {len(result.source_results)}"

    # ── Check each source is present ──────────────────────────────────
    source_names = {sr.source_name for sr in result.source_results}
    expected_sources = {
        "tavily",
        "groq_compound",
        "openai_web",
        "perplexity_sonar",
        "xai_web",
        "xai_x",
    }
    assert (
        source_names == expected_sources
    ), f"Missing sources: {expected_sources - source_names}"

    # ── Check categories ──────────────────────────────────────────────
    categories = {sr.query_category for sr in result.source_results}
    expected_categories = {
        "macro_economic",
        "regulatory_political",
        "market_analysis",
        "geopolitical_global",
        "technical_trading",
        "social_pulse",
    }
    assert (
        categories == expected_categories
    ), f"Missing categories: {expected_categories - categories}"

    # ── to_plain_text works ───────────────────────────────────────────
    plain_text = result.to_plain_text()
    assert isinstance(plain_text, str)
    assert len(plain_text) > 100, "Expected substantial plain text output"
    assert "===" in plain_text

    # ── to_news_items works ───────────────────────────────────────────
    news_items = result.to_news_items()
    assert len(news_items) == 6

    # ── Write full result to text file ────────────────────────────────
    lines: list[str] = []
    lines.append(f"NewspaperAgent Result — {result.symbol}")
    lines.append(f"Report date:  {result.report_date}")
    lines.append(f"Generated at: {result.generated_at.isoformat()}")
    lines.append(f"Written at:   {datetime.utcnow().isoformat()}")
    lines.append(f"Sources: {len(result.source_results)}")
    lines.append(f"Warnings: {len(result.warnings)}")
    lines.append("")

    if result.warnings:
        lines.append("=== WARNINGS ===")
        for w in result.warnings:
            lines.append(f"  - {w}")
        lines.append("")

    lines.append("=== GENERATED QUERIES ===")
    if result.queries:
        lines.append(f"  macro_economic:       {result.queries.macro_economic}")
        lines.append(f"  regulatory_political: {result.queries.regulatory_political}")
        lines.append(f"  market_analysis:      {result.queries.market_analysis}")
        lines.append(f"  geopolitical_global:  {result.queries.geopolitical_global}")
        lines.append(f"  technical_trading:    {result.queries.technical_trading}")
        lines.append(f"  social_pulse:         {result.queries.social_pulse}")
    lines.append("")

    lines.append("=" * 80)
    lines.append("FULL SEARCH RESULTS (to_plain_text)")
    lines.append("=" * 80)
    lines.append("")
    lines.append(plain_text)

    # ── Per-source stats ──────────────────────────────────────────────
    lines.append("")
    lines.append("=" * 80)
    lines.append("PER-SOURCE STATS")
    lines.append("=" * 80)
    for sr in result.source_results:
        content_len = len(sr.content or "")
        is_error = (sr.content or "").startswith("[ERROR]")
        lines.append(
            f"  {sr.source_name:<20} | {sr.query_category:<25} | "
            f"chars={content_len:<8} | error={is_error}"
        )

    output_text = "\n".join(lines)
    OUTPUT_FILE.write_text(output_text, encoding="utf-8")

    # ── Print summary to console ──────────────────────────────────────
    print(f"\n{'=' * 60}")
    print(f"  NewspaperAgent BTCUSDT — {len(result.source_results)} sources")
    print(f"  Output written to: {OUTPUT_FILE}")
    print(f"  Total chars: {len(plain_text):,}")
    print(f"  Warnings: {len(result.warnings)}")
    print(f"{'=' * 60}")
    for sr in result.source_results:
        status = "ERROR" if (sr.content or "").startswith("[ERROR]") else "OK"
        print(
            f"  [{status:>5}] {sr.source_name:<20} {sr.query_category:<25} {len(sr.content or ''):>8,} chars"
        )
    print(f"{'=' * 60}\n")
