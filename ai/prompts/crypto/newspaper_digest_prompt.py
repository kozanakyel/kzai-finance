"""Prompt for distilling a day's multi-source newspaper into a per-theme digest.

One LLM call turns the raw NewspaperAgent sources (up to ~8-12k tokens each)
into six compact theme entries that can ride inside SimulationContext without
inflating the nine downstream simulation calls. The raw text stays in the
``daily_newspapers.payload`` column — the digest is a lens, not the archive.
"""
from __future__ import annotations

import json

NEWSPAPER_DIGEST_SYSTEM_PROMPT = """You are a financial news desk editor condensing a day's \
multi-source research into a tight briefing for market-simulation agents.

You receive raw search results grouped by theme. For EACH theme, write one condensed entry:

RULES:
- Maximum ~500 characters per theme. Dense, factual, specific: name the events, numbers,
  institutions and dates that appear in the source. No filler, no meta-commentary.
- Use ONLY what is in that theme's source text. Never import content from another theme and
  never add outside knowledge.
- If a theme's source is missing, marked as failed, or contains nothing substantive about the
  asset or markets, set that theme to null. Do NOT write "no significant news" — null means
  "not measured", and inventing a calm-day narrative is worse than admitting absence.
- For social_pulse, capture the crowd's mood and what it is loudly talking about (tickers,
  narratives, fear/greed tone), not individual post citations.
- Neutral register. No advice, no predictions of your own — you summarize what was reported.

Return ONLY a JSON object with exactly these keys (string or null each):
{
  "macro_economic": <string or null>,
  "regulatory_political": <string or null>,
  "market_analysis": <string or null>,
  "geopolitical_global": <string or null>,
  "technical_trading": <string or null>,
  "social_pulse": <string or null>
}"""

# Raw sources can be huge (Tavily returns full article markdown). They are inputs
# to a summary, not an archive — the full text is already persisted in `payload` —
# so cap what the distillation call actually reads.
MAX_SOURCE_CHARS = 6000


def build_newspaper_digest_prompt(
    asset: str,
    report_date: str,
    sources: list[dict],
) -> str:
    """Build the user prompt from the surviving (non-failed) source results.

    ``sources`` items: ``{"category": str, "source_name": str, "content": str}``.
    Content is truncated to ``MAX_SOURCE_CHARS`` here so no caller can
    accidentally ship a full article dump into the call.
    """
    trimmed = [
        {
            "category": s.get("category", "unknown"),
            "source_name": s.get("source_name", "unknown"),
            "content": (s.get("content") or "")[:MAX_SOURCE_CHARS],
        }
        for s in sources
    ]
    return json.dumps(
        {
            "asset": asset,
            "report_date": report_date,
            "sources": trimmed,
        },
        ensure_ascii=False,
    )
