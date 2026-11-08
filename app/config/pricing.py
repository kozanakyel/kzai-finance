"""What a model call costs, to stamp an estimate on each stored call."""
from __future__ import annotations

# USD per million tokens (input, output), measured 2026-09-17 from the vendors'
# pricing pages. Used only to stamp an estimated cost on each stored call (the groq
# rows are history since 2026-10-08).
MODEL_PRICES_PER_M: dict[str, tuple[float, float]] = {
    "openai:gpt-5-mini": (0.25, 2.00),
    "openai:gpt-5-nano": (0.05, 0.40),
    "groq:openai/gpt-oss-120b": (0.15, 0.60),
    "groq:openai/gpt-oss-20b": (0.075, 0.30),
    # Anthropic list prices, 2026-10-08. Haiku 5.5 doubles to (0.50, 2.50) above a
    # 100K-token prompt; a persona or analyst prompt is far below that.
    "anthropic:claude-haiku-5-5": (0.10, 0.50),
    "anthropic:claude-sonnet-5-5": (2.00, 10.00),
    # The backup when Claude cannot answer. DeepSeek's first-party rate as most
    # sources cited it on 2026-11-08; not read off the official page.
    "deepseek:deepseek-flash": (0.30, 1.20),
}


def estimate_cost_usd(model_key: str, tokens_in: int, tokens_out: int) -> float:
    price = MODEL_PRICES_PER_M.get(model_key)
    if price is None:
        return 0.0
    return round((tokens_in * price[0] + tokens_out * price[1]) / 1_000_000.0, 6)
