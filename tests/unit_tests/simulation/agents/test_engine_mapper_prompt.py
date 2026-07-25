"""Engine mapper prompt contracts (plan 007 D3)."""
from __future__ import annotations

from ai.prompts.simulation.engine_mapper_prompt import (
    ENGINE_MAPPER_SYSTEM_PROMPT,
    build_engine_mapper_prompt,
)


def test_system_prompt_distinguishes_the_two_volatilities():
    """The house volatility rule: name which number you mean, always."""
    assert "volatility" in ENGINE_MAPPER_SYSTEM_PROMPT
    assert "realized_vol_pct" in ENGINE_MAPPER_SYSTEM_PROMPT
    assert "intraday range" in ENGINE_MAPPER_SYSTEM_PROMPT
    assert "sigma" in ENGINE_MAPPER_SYSTEM_PROMPT


def test_system_prompt_names_all_four_signals_and_bounds():
    for signal in (
        "crowd_excitement", "directional_bias", "news_shock", "uncertainty"
    ):
        assert signal in ENGINE_MAPPER_SYSTEM_PROMPT
    assert "[-1.0, 1.0]" in ENGINE_MAPPER_SYSTEM_PROMPT
    assert "[0.0, 1.0]" in ENGINE_MAPPER_SYSTEM_PROMPT
    assert "rationale" in ENGINE_MAPPER_SYSTEM_PROMPT


def test_system_prompt_forbids_parameter_output():
    """The LLM emits signals, never engine parameters or predictions."""
    assert "never output parameters" in ENGINE_MAPPER_SYSTEM_PROMPT


def test_system_prompt_has_no_invented_defaults():
    """Nulls mean less evidence, not guesses."""
    assert "do not guess" in ENGINE_MAPPER_SYSTEM_PROMPT


def test_user_prompt_embeds_context_and_demands_json():
    context_json = '{"symbol": "BTCUSDT", "volatility": 2.5}'
    prompt = build_engine_mapper_prompt(context_json)
    assert context_json in prompt
    assert "JSON" in prompt
    assert "realized_vol_pct" in prompt  # the distinction repeated at ask time
