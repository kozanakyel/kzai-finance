"""What a model call costs, to stamp an estimate on each report. Copied from KZAI."""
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
    # Read from platform.claude.com/docs/en/about-claude/pricing on 2027-01-01.
    "anthropic:claude-sonnet-5-6": (2.00, 10.00),
    "anthropic:claude-opus-5-6": (4.00, 20.00),
    # The backup when Claude cannot answer. DeepSeek's first-party rate as most
    # sources cited it on 2026-11-08; not read off the official page.
    "deepseek:deepseek-flash": (0.30, 1.20),
    # The after-budget chain (config/models.yaml chains), read from OpenRouter /models and Respan /api/models on
    # 2026-12-19. Respan's DeepSeek price is a discount valid until 2026-12-21 01:00 UTC; list (0.15, 0.60).
    "openrouter-free:z-ai/glm-5.3:free": (0.0, 0.0),
    "openrouter-free:nvidia/nemotron-3-ultra-550b-a55b:free": (0.0, 0.0),
    "openrouter-free:prime-intellect/intellect-4:free": (0.0, 0.0),
    "respan:subquadratic/subq-savant-1.4": (0.0, 0.0),
    "respan:meta/muse-ember-1.1": (0.07, 0.35),
    "respan:inkling-2-mini": (0.075, 0.30),
    "openrouter-paid:deepseek/deepseek-v4.1-flash-1214": (0.034, 0.60),
    "openrouter-paid:meta/muse-ember-1.1": (0.07, 0.35),
    "openrouter-paid:thinkingmachines/inkling-2-mini": (0.025, 0.099),
    "respan:respan/deepseek-v4.1-flash-1214": (0.0525, 0.21),
}


def price_key(model_name: str | None, provider: str | None = None) -> str | None:
    """The table's key for a response's model (``claude-sonnet-5-5`` -> ``anthropic:claude-sonnet-5-5``)."""
    if not model_name:
        return None
    if model_name in MODEL_PRICES_PER_M:
        return model_name
    if provider and f"{provider}:{model_name}" in MODEL_PRICES_PER_M:
        return f"{provider}:{model_name}"
    return next((k for k in MODEL_PRICES_PER_M if k.split(":", 1)[1] == model_name), None)


# Anthropic prompt caching: writing a 5-minute cache entry costs 1.25x the input price, reading it 0.1x.
CACHE_WRITE_MULT = 1.25
CACHE_READ_MULT = 0.10


def estimate_cost_usd(model_key: str, tokens_in: int, tokens_out: int, cache_read: int = 0, cache_write: int = 0) -> float:
    """``tokens_in`` is every input token of the call, cached ones included (as PydanticAI reports it)."""
    price = MODEL_PRICES_PER_M.get(model_key)
    if price is None:
        return 0.0
    plain = max(0, tokens_in - cache_read - cache_write)
    cost_in = (plain + cache_write * CACHE_WRITE_MULT + cache_read * CACHE_READ_MULT) * price[0]
    return round((cost_in + tokens_out * price[1]) / 1_000_000.0, 6)


def usage_cost(model_key: str, usage: dict) -> float:
    """The cost of one call from its usage dict (input, output and the cached part of the input)."""
    return estimate_cost_usd(
        model_key,
        int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0),
        int(usage.get("output_tokens") or usage.get("completion_tokens") or 0),
        int(usage.get("cache_read_tokens") or 0),
        int(usage.get("cache_write_tokens") or 0),
    )
