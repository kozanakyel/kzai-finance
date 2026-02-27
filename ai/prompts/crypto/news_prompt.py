"""System and user-prompt templates for the news-fetching LLM service."""

NEWS_SYSTEM_PROMPT: str = (
    "You are a factual crypto market research assistant. "
    "Provide concise, objective summaries of events that affect cryptocurrency prices. "
    "Focus on verifiable facts, not speculation."
)


def build_news_user_prompt(target_date_iso: str, asset: str) -> str:
    return f"""Date: {target_date_iso}
Asset: {asset}

Provide concise daily news that could affect {asset} price:
1. US politics and macro policy updates
2. Federal Reserve decisions or commentary
3. Influential trader/institution positioning
4. {asset}-specific adoption/regulatory/market updates

For each item include headline, short summary, and expected market impact."""
