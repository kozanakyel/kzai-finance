"""Prompts for NewspaperAgent search tools.

System prompts for the 6 parallel search providers and user-prompt builder
for the xAI X (Twitter) search tool.
"""

from __future__ import annotations

import json

NEWSPAPER_RESEARCH_SYSTEM_PROMPT: str = (
    "You are a senior financial research analyst. "
    "Provide comprehensive, factual, data-rich answers with precise figures. "
    "Include all relevant details — do not summarize or truncate."
)

NEWSPAPER_X_SEARCH_SYSTEM_PROMPT: str = (
    "You are a social media analyst monitoring crypto/finance X (Twitter). "
    "Find the most popular and engaging posts. For each tweet list: "
    "full text content, author handle (@username), and engagement context. "
    "Return ALL tweets — do not summarize or omit any."
)


def build_newspaper_x_search_prompt(asset: str, report_date: str, query: str) -> str:
    """Build the user prompt for the xAI X/Twitter search tool.

    Returns a ``json.dumps(…, ensure_ascii=False)`` string with schema::

        {"asset": str, "report_date": str, "query": str}
    """
    return json.dumps(
        {
            "instruction": (
                f"Find the top 20 most popular and engaging tweets about {asset} and crypto "
                f"posted on {report_date}. For EACH tweet provide:\n"
                f"1. Full tweet text (complete, not truncated)\n"
                f"2. Author handle (@username)\n"
                f"3. Engagement context (likes, retweets, replies if available)\n\n"
                f"List all 20 tweets. Do not summarize — include the full content of every tweet."
            ),
            "asset": asset,
            "report_date": report_date,
            "query": query,
        },
        ensure_ascii=False,
    )
