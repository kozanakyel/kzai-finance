"""The game theorist reasons from evidence, not from the market maker's verdict (fix B2b).

`GameTheoristAgent` runs after `MarketMakerAgent` and consumes its decision. That
ordering is deliberate and documented (`ai/agents/simulation/AGENTS.md`: steps 3
and 4 "MUST NOT be parallelized"), so this fix does not touch it.

What it does change is *what* crosses the boundary. The summary handed to the
game theorist used to open with:

    Short-term bias: bullish, Long-term bias: bearish, Strategy: ..., Crowded side: short

— the market maker's directional conclusion, given to an agent that is then asked
for a directional conclusion of its own. Across the 12 stored runs of
2026-08-15..28 the two matched **12 times out of 12**. The report agent then
weighted them as two independent voters (0.35 + 0.25 = 0.60) against the
population's 0.40, so a copy of one opinion outvoted the population every run.

The market maker's evidence still travels. Its verdict does not.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest

from ai.agents.simulation.game_theorist_agent import GameTheoristAgent
from ai.prompts.simulation.population_summary import (
    WITHHELD_FROM_GAME_THEORIST,
    build_market_maker_evidence_summary,
)
from ai.schemas.simulation.game_theory import GameTheoryEvaluation, TrapType
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.simulation_context import SimulationContext

from datetime import date


def _decision(**overrides) -> MarketMakerDecision:
    base = dict(
        short_term_bias="bullish",
        long_term_bias="bearish",
        preferred_strategy="Push price up into clustered short stops, then fade.",
        liquidity_hunt_zone="Stops clustered above $80,000",
        utility_score=0.71,
        risk_to_strategy="A macro bid absorbs the squeeze and the fade fails.",
        crowded_side="short",
    )
    base.update(overrides)
    return MarketMakerDecision(**base)


# ── The summary itself ───────────────────────────────────────────────────────

@pytest.mark.parametrize("verdict_field", WITHHELD_FROM_GAME_THEORIST)
def test_the_market_makers_verdict_is_withheld(verdict_field: str) -> None:
    """Neither directional conclusion may appear, by label or by value."""
    decision = _decision(short_term_bias="bullish", long_term_bias="bearish")

    summary = build_market_maker_evidence_summary(decision)

    assert verdict_field.replace("_", " ") not in summary.lower()
    assert getattr(decision, verdict_field) not in summary


def test_the_old_anchoring_line_is_gone() -> None:
    """The exact string that produced 12/12 agreement."""
    summary = build_market_maker_evidence_summary(_decision())

    assert "Short-term bias:" not in summary
    assert "Long-term bias:" not in summary


def test_the_evidence_still_travels() -> None:
    """Withholding the verdict must not starve the game theorist of inputs.

    `crowded_side` in particular is load-bearing — the prompt's trap rules are
    written against it.
    """
    summary = build_market_maker_evidence_summary(_decision())

    assert "Crowded side: short" in summary
    assert "Push price up into clustered short stops" in summary
    assert "Stops clustered above $80,000" in summary
    assert "A macro bid absorbs the squeeze" in summary
    assert "0.71" in summary


def test_a_bearish_market_maker_leaks_nothing_either() -> None:
    """Symmetry: the withholding is structural, not tuned to one direction."""
    summary = build_market_maker_evidence_summary(
        _decision(short_term_bias="bearish", long_term_bias="bullish")
    )

    assert "bearish" not in summary.lower()
    assert "bullish" not in summary.lower()


def test_an_empty_decision_produces_a_summary_not_a_crash() -> None:
    summary = build_market_maker_evidence_summary(MarketMakerDecision())

    assert "Crowded side: unknown" in summary


# ── The agent wires it through ───────────────────────────────────────────────

async def test_the_agent_sends_evidence_without_the_verdict() -> None:
    """Pin it at the boundary the LLM actually sees."""
    agent = GameTheoristAgent()
    agent._service.execute = AsyncMock(  # type: ignore[method-assign]
        return_value=GameTheoryEvaluation(
            trap_type=TrapType.BEAR_TRAP,
            trap_probability=0.7,
            short_term_bias="bearish",
        )
    )

    await agent.run(
        context=SimulationContext(
            symbol="BTCUSDT", asset="Bitcoin", simulation_date=date(2026, 8, 28),
            latest_price=79424.75, price_change_24h_pct=-1.06,
            price_change_7d_pct=2.7, volatility=3.7,
        ),
        market_pressure=MarketPressureResult(
            total_buy_pressure=0.14, total_sell_pressure=0.47,
            total_hold_percentage=0.39, weighted_capital_flow=-0.06,
            dominant_emotion="neutral", net_market_bias="bearish", bias_strength=0.55,
        ),
        market_maker=_decision(short_term_bias="bullish"),
    )

    prompt = agent._service.execute.call_args.args[0]
    market_maker_block = prompt.split("Market maker model:")[1]

    assert "Crowded side: short" in market_maker_block
    assert "Short-term bias:" not in market_maker_block


async def test_the_game_theorist_may_still_disagree_with_the_market_maker() -> None:
    """The whole point: its verdict is its own, not a copy.

    With the anchor removed, a bearish game-theory read must survive a bullish
    market maker instead of being overwritten by it.
    """
    agent = GameTheoristAgent()
    agent._service.execute = AsyncMock(  # type: ignore[method-assign]
        return_value=GameTheoryEvaluation(
            trap_type=TrapType.BULL_TRAP,
            trap_probability=0.66,
            short_term_bias="bearish",
        )
    )

    result = await agent.run(
        context=SimulationContext(
            symbol="BTCUSDT", asset="Bitcoin", simulation_date=date(2026, 8, 28),
            latest_price=79424.75, price_change_24h_pct=-1.06,
            price_change_7d_pct=2.7, volatility=3.7,
        ),
        market_pressure=MarketPressureResult(
            total_buy_pressure=0.14, total_sell_pressure=0.47,
            total_hold_percentage=0.39, weighted_capital_flow=-0.06,
            dominant_emotion="neutral", net_market_bias="bearish", bias_strength=0.55,
        ),
        market_maker=_decision(short_term_bias="bullish"),
    )

    assert result.short_term_bias == "bearish"


# ── The prompt says why the field is missing ─────────────────────────────────

def test_the_prompt_explains_the_deliberate_omission() -> None:
    """Otherwise the model may read a missing field as missing data."""
    from ai.prompts.simulation.game_theory_prompt import GAME_THEORY_SYSTEM_PROMPT

    assert "WITHHOLDS its own directional verdict" in GAME_THEORY_SYSTEM_PROMPT
    assert "not copied from another agent's conclusion" in GAME_THEORY_SYSTEM_PROMPT
