"""Prompt-cached input tokens are priced at Anthropic's cache rates — free tier."""
from __future__ import annotations

import pytest

from app.config.pricing import MODEL_PRICES_PER_M, estimate_cost_usd, usage_cost

pytestmark = pytest.mark.free

HAIKU = "anthropic:claude-haiku-5-5"


def test_no_cache_is_the_plain_price():
    p_in, p_out = MODEL_PRICES_PER_M[HAIKU]
    assert estimate_cost_usd(HAIKU, 1_000_000, 0) == pytest.approx(p_in)
    assert estimate_cost_usd(HAIKU, 0, 1_000_000) == pytest.approx(p_out)


def test_cache_read_and_write_rates():
    p_in, _ = MODEL_PRICES_PER_M[HAIKU]
    # 1M input: 600k read from cache, 300k written, 100k plain
    cost = estimate_cost_usd(HAIKU, 1_000_000, 0, cache_read=600_000, cache_write=300_000)
    assert cost == pytest.approx(p_in * (0.1 + 0.6 * 0.10 + 0.3 * 1.25))


def test_usage_cost_reads_the_usage_dict():
    usage = {"input_tokens": 8000, "output_tokens": 200, "cache_read_tokens": 7800, "cache_write_tokens": 0}
    assert usage_cost(HAIKU, usage) == estimate_cost_usd(HAIKU, 8000, 200, 7800, 0)
    assert usage_cost(HAIKU, usage) < estimate_cost_usd(HAIKU, 8000, 200)
    assert usage_cost(HAIKU, {}) == 0.0
