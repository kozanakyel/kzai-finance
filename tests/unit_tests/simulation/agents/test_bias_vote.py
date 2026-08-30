"""Regression tests for the weighted bias vote (fix B1).

Twelve stored runs (2026-08-15..28, BTCUSDT) returned `final_short_term_bias =
"bullish"` — every single one. The vote itself was not the cause there; the
sub-agents genuinely voted bullish. But auditing it turned up a second, silent
way to produce exactly that symptom:

    scores = {"bullish": 0.0, "bearish": 0.0, "neutral": 0.0}
    ...
    return max(scores, key=lambda k: scores[k])

`max` returns the FIRST key holding the maximum, and "bullish" was first in the
dict literal. So bullish won every tie — including the all-zero tie reached when
no label parsed at all. A drifting LLM schema emitting "up" or "long" would have
produced a confident bullish verdict resting on zero votes, with no log line and
no warning.

Pinned here:
  1. a tie between two directions resolves to neutral, never to dict order,
  2. an all-unreadable ballot resolves to neutral rather than bullish,
  3. unreadable labels are disclosed in the result's warnings,
  4. a clean majority is still decided on the weights.
"""
from __future__ import annotations

from datetime import date

import pytest

from ai.agents.simulation.simulation_report_agent import (
    VALID_BIASES,
    SimulationReportAgent,
)
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.game_theory import GameTheoryEvaluation
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.personality import (
    MarketAction,
    PersonalityDecision,
    TimeHorizon,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet, ScenarioType
from ai.schemas.simulation.simulation_context import SimulationContext


_vote = SimulationReportAgent._weighted_bias_vote


# ── 1. Ties never produce a direction ────────────────────────────────────────

def test_a_two_way_tie_resolves_to_neutral_not_dict_order() -> None:
    """bullish 0.5 vs bearish 0.5 is a disagreement, not a bullish call."""
    verdict, unknown = _vote([("bullish", 0.5), ("bearish", 0.5)])

    assert verdict == "neutral"
    assert unknown == []


def test_bullish_no_longer_wins_a_tie_by_being_first() -> None:
    """The exact shape of the old bug: equal weight, bullish declared first."""
    listed_first, _ = _vote([("bullish", 0.4), ("bearish", 0.4)])
    listed_last, _ = _vote([("bearish", 0.4), ("bullish", 0.4)])

    assert listed_first == listed_last == "neutral", (
        "vote order must not decide the verdict"
    )


def test_a_tie_that_includes_neutral_still_resolves_to_neutral() -> None:
    verdict, _ = _vote([("bullish", 0.5), ("neutral", 0.5)])

    assert verdict == "neutral"


def test_float_addition_still_counts_as_a_win() -> None:
    """0.35 + 0.25 must beat 0.40 — not tie with it through float drift.

    This is the live short-term weighting, so a tolerance bug here would turn
    every real verdict into "neutral".
    """
    verdict, _ = _vote([("bearish", 0.40), ("bullish", 0.35), ("bullish", 0.25)])

    assert verdict == "bullish"


# ── 2. Unreadable labels ─────────────────────────────────────────────────────

@pytest.mark.parametrize("drifted", ["up", "long", "positive", "BULLISH!", "", "  "])
def test_an_unreadable_ballot_resolves_to_neutral(drifted: str) -> None:
    """Every weight dropped means no verdict is supported — not a bullish one."""
    verdict, unknown = _vote([(drifted, 0.40), (drifted, 0.35), (drifted, 0.25)])

    assert verdict == "neutral"
    assert len(unknown) == 3


def test_unreadable_labels_are_returned_for_disclosure() -> None:
    verdict, unknown = _vote([("bearish", 0.40), ("up", 0.35), ("neutral", 0.25)])

    assert unknown == ["up"]
    assert verdict == "bearish"          # decided by the votes that did parse


def test_none_is_treated_as_unreadable_not_as_a_vote() -> None:
    verdict, unknown = _vote([(None, 0.40), ("bearish", 0.35)])  # type: ignore[list-item]

    assert verdict == "bearish"
    assert unknown == ["None"]


# ── 3. Labels that should still parse ────────────────────────────────────────

@pytest.mark.parametrize("label", VALID_BIASES)
def test_every_valid_label_parses(label: str) -> None:
    verdict, unknown = _vote([(label, 0.9)])

    assert verdict == label
    assert unknown == []


@pytest.mark.parametrize("messy", ["Bullish", "BULLISH", " bullish "])
def test_case_and_surrounding_space_are_tolerated(messy: str) -> None:
    verdict, unknown = _vote([(messy, 0.9)])

    assert verdict == "bullish"
    assert unknown == []


# ── 4. The warning reaches the persisted result ──────────────────────────────

def _decision(ptype, action: MarketAction) -> PersonalityDecision:
    return PersonalityDecision(
        personality_type=ptype,
        action=action,
        confidence=0.6,
        reasoning="fixture",
        time_horizon=TimeHorizon.SHORT_TERM,
        risk_level="medium",
        capital_flow_score=0.0,
        market_impact=0.1,
    )


def _pressure(net_bias: str) -> MarketPressureResult:
    return MarketPressureResult(
        total_buy_pressure=0.3,
        total_sell_pressure=0.3,
        total_hold_percentage=0.4,
        weighted_capital_flow=0.0,
        dominant_emotion="neutral",
        net_market_bias=net_bias,
        bias_strength=0.2,
        decisions=[
            _decision(p.type, MarketAction.HOLD) for p in DEFAULT_PERSONALITY_PROFILES
        ],
        total_market_impact=0.6,
    )


async def _run(net_bias: str, mm_short: str) -> list[str]:
    result = await SimulationReportAgent().run(
        context=SimulationContext(
            symbol="BTCUSDT", asset="Bitcoin", simulation_date=date(2026, 8, 28),
            latest_price=79424.75, price_change_24h_pct=-1.06, price_change_7d_pct=2.7,
            volatility=3.7, overall_sentiment=0.0,
        ),
        market_pressure=_pressure(net_bias),
        scenarios=OracleScenarioSet(
            dominant_scenario=ScenarioType.BASE, overall_confidence=0.5
        ),
        game_theory=GameTheoryEvaluation(),
        market_maker=MarketMakerDecision(short_term_bias=mm_short),
    )
    return result.warnings


async def test_a_drifted_label_is_disclosed_in_the_run_warnings() -> None:
    warnings = await _run(net_bias="bearish", mm_short="up")

    unparsed = [w for w in warnings if "Unreadable bias label" in w]
    assert len(unparsed) == 1
    assert "'up'" in unparsed[0]


async def test_a_clean_run_adds_no_unparsed_warning() -> None:
    warnings = await _run(net_bias="bearish", mm_short="bullish")

    assert not [w for w in warnings if "Unreadable bias label" in w]
