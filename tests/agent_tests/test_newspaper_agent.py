"""Real-world integration test for NewspaperAgent — BTCUSDT.

Calls all 6 search tools against live APIs and writes the full result
to a text file in this test directory for inspection.

Run:
    pytest tests/agent_tests/test_newspaper_agent.py -s -v
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import pytest

from ai.schemas.crypto.newspaper_response import NewspaperResult, SourceResult

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent
OUTPUT_FILE = OUTPUT_DIR / "newspaper_btcusdt_result_daily.txt"


@pytest.mark.asyncio
async def test_newspaper_agent_btcusdt_real(
    real_newspaper_agent,
    btcusdt_test_values: dict[str, object],
):
    """Run NewspaperAgent for BTCUSDT and write full results to a text file."""
    symbol = str(btcusdt_test_values["symbol"])
    asset = str(btcusdt_test_values["asset"])
    report_date = str(btcusdt_test_values["report_date"])
    allowed_sources = set(btcusdt_test_values["allowed_sources"])
    expected_categories = set(btcusdt_test_values["expected_categories"])

    result: NewspaperResult = await real_newspaper_agent.run(
        symbol,
        report_date=report_date,
    )

    # ── Basic assertions ──────────────────────────────────────────────
    assert isinstance(result, NewspaperResult)
    assert result.symbol == symbol
    assert result.asset == asset
    assert result.queries is not None
    assert (
        len(result.source_results) == 6
    ), f"Expected 6 source results, got {len(result.source_results)}"

    # ── Check every source is one this agent may route to ─────────────
    # Not an equality check: a section that falls back reports its second leg,
    # so the set of names varies run to run. The categories below are the
    # contract — one entry per theme, whichever tool answered.
    source_names = {sr.source_name for sr in result.source_results}
    assert (
        source_names <= allowed_sources
    ), f"Unknown sources: {source_names - allowed_sources}"

    # ── Check categories ──────────────────────────────────────────────
    categories = {sr.query_category for sr in result.source_results}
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
