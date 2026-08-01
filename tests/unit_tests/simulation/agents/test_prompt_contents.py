"""Unit tests verifying simulation prompt completeness and structure."""
from __future__ import annotations

import pytest

from ai.prompts.simulation.personality_prompts import (
    PERSONALITY_SYSTEM_PROMPTS,
    build_personality_prompt,
)
from ai.prompts.simulation.scenario_prompt import (
    SCENARIO_GENERATOR_SYSTEM_PROMPT,
    build_scenario_prompt,
)
from ai.prompts.simulation.market_maker_prompt import (
    MARKET_MAKER_SYSTEM_PROMPT,
    build_market_maker_prompt,
)
from ai.prompts.simulation.game_theory_prompt import (
    GAME_THEORY_SYSTEM_PROMPT,
    build_game_theory_prompt,
)


def test_all_6_personality_prompts_exist() -> None:
    expected = {
        "fomo_trader", "methodical_investor", "whale_accumulator",
        "cautious_investor", "speculator", "panic_seller",
    }
    assert set(PERSONALITY_SYSTEM_PROMPTS.keys()) == expected


def test_all_personality_prompts_non_empty() -> None:
    for name, prompt in PERSONALITY_SYSTEM_PROMPTS.items():
        assert len(prompt) > 100, f"Prompt for {name} is too short"


def test_personality_prompts_contain_json_format() -> None:
    for name, prompt in PERSONALITY_SYSTEM_PROMPTS.items():
        assert "action" in prompt.lower(), f"{name} prompt missing 'action' field"
        assert "confidence" in prompt.lower(), f"{name} prompt missing 'confidence' field"


def test_scenario_system_prompt_contains_required_fields() -> None:
    assert "probability" in SCENARIO_GENERATOR_SYSTEM_PROMPT
    assert "key_catalyst" in SCENARIO_GENERATOR_SYSTEM_PROMPT
    assert "invalidation_condition" in SCENARIO_GENERATOR_SYSTEM_PROMPT


def test_market_maker_system_prompt_has_disclaimer_instruction() -> None:
    assert "disclaimer" in MARKET_MAKER_SYSTEM_PROMPT.lower()
    assert "simulated" in MARKET_MAKER_SYSTEM_PROMPT.lower()


def test_game_theory_system_prompt_has_trap_type() -> None:
    assert "trap_type" in GAME_THEORY_SYSTEM_PROMPT
    assert "bull_trap" in GAME_THEORY_SYSTEM_PROMPT


def test_personality_prompt_builder_includes_context() -> None:
    ctx = '{"symbol": "BTCUSDT", "latest_price": 95000}'
    prompt = build_personality_prompt(ctx)
    assert "BTCUSDT" in prompt or "market conditions" in prompt.lower()


def test_scenario_prompt_builder_wraps_context() -> None:
    ctx = '{"symbol": "BTCUSDT", "ml_prediction": "UP"}'
    prompt = build_scenario_prompt(ctx)
    assert "BTCUSDT" in prompt or "scenario" in prompt.lower()


def test_personality_prompts_document_newspaper_sections() -> None:
    """Plan 014: every archetype is told about its pages and the null semantics."""
    for name, prompt in PERSONALITY_SYSTEM_PROMPTS.items():
        assert "newspaper_sections" in prompt, f"{name} prompt missing newspaper_sections"


def test_full_context_prompts_document_newspaper_digest() -> None:
    """Scenario/MM/GT serialize the full context, so their prompts must define the field."""
    for label, prompt in (
        ("scenario", SCENARIO_GENERATOR_SYSTEM_PROMPT),
        ("market_maker", MARKET_MAKER_SYSTEM_PROMPT),
        ("game_theory", GAME_THEORY_SYSTEM_PROMPT),
    ):
        assert "newspaper_digest" in prompt, f"{label} prompt missing newspaper_digest"
