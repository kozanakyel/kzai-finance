"""Prompt for distilling a day's multi-source newspaper into a per-theme digest.

One LLM call turns the raw NewspaperAgent sources into six compact theme entries the crowd
can read as their own pages. The raw text stays in the ``daily_newspapers.payload`` column:
the digest is a lens, not the archive.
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
- social_pulse can have two sources: a web page of social posts and an X page of the day's
  top posts. Use both. Keep at least one concrete number or price level from each source
  that has one, so neither the market-structure facts nor the crowd's own claims are lost.
- Neutral register. No advice, no predictions of your own — you summarize what was reported.

OUTPUT FORMAT (exact):
- Your whole answer is one JSON object and nothing else: the first character is { and the last
  is }. No markdown fences, no words before or after it.
- Exactly these six keys, in this order: "macro_economic", "regulatory_political",
  "market_analysis", "geopolitical_global", "technical_trading", "social_pulse".
- Each value is either null or ONE line of plain text: no line breaks, no tabs, no other control
  characters, and no double quotes inside it (use single quotes when quoting). Separate facts with
  "; ". Write numbers exactly as the source gives them.

EXAMPLE (illustrative, not real news; the geopolitical source had failed):
{"macro_economic": "US CPI 3.4% YoY in September vs 3.2% consensus; core 3.1%; 10y yield rose to 4.9%; Fed's Waller said further hikes 'remain on the table'.", "regulatory_political": "SEC opened a 21-day comment period on a staking ETF filing; Senate Banking scheduled a market-structure markup for next week.", "market_analysis": "US spot BTC ETFs saw -$640M net over three sessions (IBIT -$410M); exchange reserves fell 1.2% on the week; perpetual funding turned negative on Binance.", "geopolitical_global": null, "technical_trading": "BTC tested $77,500 support; CME basis narrowed to 5.1% annualized; 25-delta put skew widened to 6 vols.", "social_pulse": "Mood fearful after the CPI print; posts focus on a $70k target and ETF outflows; 'capitulation' trending."}"""

# The call reads sources whole up to this budget. A day's sources measured 270K to 540K
# characters in October 2026, mostly one raw page, at about 2.1 characters a token. 200K stays
# below the model's higher price tier (100K tokens) and far from its context limit: small
# sources are always whole and only the largest shortens. The retry budget is for a call the
# provider refused: a shorter digest is better than a day where nobody reads a paper.
MAX_DIGEST_INPUT_CHARS = 200_000
RETRY_DIGEST_INPUT_CHARS = 60_000


def fit_sources(lengths: list[int], budget: int) -> int | None:
    """The per-source cap that makes ``lengths`` fit ``budget``; None when they fit whole."""
    if sum(lengths) <= budget:
        return None
    remaining, left = budget, len(lengths)
    for n in sorted(lengths):
        share = remaining // left
        if n > share:
            return share
        remaining -= n
        left -= 1
    return None


def build_newspaper_digest_prompt(
    asset: str,
    report_date: str,
    sources: list[dict],
    budget: int = MAX_DIGEST_INPUT_CHARS,
) -> str:
    """Build the user prompt from the surviving (non-failed) source results.

    ``sources`` items: ``{"category": str, "source_name": str, "content": str}``.
    Every source goes in whole unless the day's total passes ``budget``.
    """
    cap = fit_sources([len(s.get("content") or "") for s in sources], budget)
    trimmed = [
        {
            "category": s.get("category", "unknown"),
            "source_name": s.get("source_name", "unknown"),
            "content": (s.get("content") or "") if cap is None else (s.get("content") or "")[:cap],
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
