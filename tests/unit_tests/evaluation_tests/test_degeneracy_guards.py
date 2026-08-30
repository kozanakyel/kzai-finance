"""Degeneracy guards on the track record (fixes C1 and A4).

The 2026-08-15..28 window emitted "bullish" in 12 runs out of 12 while posting a
respectable-looking 64% on a raw next-day sign count. Both facts were true and
the second one voids the first: a constant scores the base rate of whatever it
names, and 64% was exactly that window's up-day rate — the score a coin stuck on
"up" would have posted. (Replayed through this module's ±1% banding the same runs
score 36.4%. Neither number is measuring the model.)

Nothing in the report showed it. These guards make constancy a reported quantity
so it can never hide inside an accuracy number again:

  C1 — `bias_variance`: distinct values of the scored verdict, and whether it is
       effectively constant.
  A4 — `archetype_variance`: the same question per personality cohort, since four
       of six emitted zero BUYs across the whole window.

Both verdicts are nullable: under MIN_VARIANCE_SAMPLE runs there is nothing to
judge, and a fabricated "not degenerate" would read as a clean bill of health.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest

from ai.evaluation.track_record import evaluate_track_record
from core.domain.entities import DailyPrice
from core.domain.evaluation import MIN_VARIANCE_SAMPLE
from core.domain.simulation_record import SimulationRunRecord

START = date(2026, 8, 15)


def _price(day_offset: int, close: float) -> DailyPrice:
    return DailyPrice(
        date=START + timedelta(days=day_offset),
        open=close, high=close, low=close, close=close,
        volume=1.0, buy_volume=0.5, sell_volume=0.5,
        price_change_pct=0.0, volatility=0.0, buy_sell_ratio=1.0,
    )


def _rising_prices(n: int) -> list[DailyPrice]:
    """A steady uptrend — the regime the real degeneracy appeared in."""
    return [_price(i, 60000.0 * (1.02 ** i)) for i in range(n + 2)]


def _payload(actions: dict[str, str]) -> dict:
    """Minimal payload carrying one decision per archetype."""
    return {
        "market_pressure": {
            "decisions": [
                {"personality_type": archetype, "action": action}
                for archetype, action in actions.items()
            ]
        }
    }


def _run(
    day_offset: int,
    bias: str,
    actions: dict[str, str] | None = None,
) -> SimulationRunRecord:
    return SimulationRunRecord(
        run_id=uuid4(),
        symbol="BTCUSDT",
        simulation_date=START + timedelta(days=day_offset),
        generated_at=datetime(2026, 8, 15, 12, 0, 0) + timedelta(days=day_offset),
        final_short_term_bias=bias,
        final_medium_term_bias=bias,
        final_confidence=0.65,
        total_buy_pressure=0.15, total_sell_pressure=0.47,
        total_hold_percentage=0.38, weighted_capital_flow=-0.06,
        dominant_emotion="neutral", net_market_bias="bearish",
        payload=_payload(actions) if actions else {},
    )


# ── C1: the scored verdict ───────────────────────────────────────────────────

def test_a_constant_verdict_is_reported_as_degenerate() -> None:
    """The real shape: one value, every run, through a rising market."""
    runs = [_run(i, "bullish") for i in range(12)]

    report = evaluate_track_record(runs, _rising_prices(12))

    variance = report.bias_variance
    assert variance is not None
    assert variance.n == 12
    assert variance.distinct_values == 1
    assert variance.dominant_value == "bullish"
    assert variance.dominant_share == pytest.approx(1.0)
    assert variance.is_degenerate is True
    assert report.is_degenerate is True


def test_a_degenerate_verdict_still_posts_a_flattering_hit_rate() -> None:
    """The whole point of the guard: accuracy alone would not have caught this.

    Every run says bullish and the market rises every day, so the hit rate is a
    perfect 1.0 — while the verdict carries exactly zero information.
    """
    runs = [_run(i, "bullish") for i in range(12)]

    report = evaluate_track_record(runs, _rising_prices(12))

    assert report.hit_rate == pytest.approx(1.0)
    assert report.is_degenerate is True, (
        "a perfect hit rate must not mask a constant verdict"
    )


def test_one_dissenting_run_in_twelve_is_still_degenerate() -> None:
    """11/12 leaves an 8% minority — below the 20% floor."""
    runs = [_run(i, "bullish") for i in range(11)] + [_run(11, "bearish")]

    report = evaluate_track_record(runs, _rising_prices(12))

    assert report.bias_variance.distinct_values == 2
    assert report.bias_variance.is_degenerate is True


def test_a_genuinely_varying_verdict_is_not_degenerate() -> None:
    biases = ["bullish", "bearish", "neutral", "bullish", "bearish",
              "bullish", "neutral", "bearish", "bullish", "bearish"]
    runs = [_run(i, b) for i, b in enumerate(biases)]

    report = evaluate_track_record(runs, _rising_prices(10))

    assert report.bias_variance.distinct_values == 3
    assert report.bias_variance.is_degenerate is False
    assert report.is_degenerate is False


def test_the_verdict_is_unjudged_below_the_sample_floor() -> None:
    """Too few runs to accuse: None, never a fabricated False."""
    runs = [_run(i, "bullish") for i in range(MIN_VARIANCE_SAMPLE - 1)]

    report = evaluate_track_record(runs, _rising_prices(MIN_VARIANCE_SAMPLE))

    assert report.bias_variance.is_degenerate is None
    assert report.is_degenerate is False      # unjudged is not an accusation


def test_no_runs_leaves_the_variance_empty_not_zero() -> None:
    report = evaluate_track_record([], _rising_prices(3))

    assert report.bias_variance.n == 0
    assert report.bias_variance.dominant_share is None
    assert report.bias_variance.is_degenerate is None


def test_the_medium_bias_is_scored_when_that_field_is_selected() -> None:
    runs = [_run(i, "bullish") for i in range(6)]
    for record in runs:
        record.final_medium_term_bias = "bearish"

    report = evaluate_track_record(runs, _rising_prices(8), horizon_days=7,
                                   bias_field="medium")

    assert report.bias_variance.field_name == "final_medium_term_bias"
    assert report.bias_variance.dominant_value == "bearish"


def test_variance_counts_runs_the_market_cannot_score_yet() -> None:
    """A verdict is constant whether or not a realized close exists for it.

    Deliberately different from `n_evaluated`: withholding the degeneracy signal
    until prices catch up would hide it exactly when it is newest.
    """
    runs = [_run(i, "bullish") for i in range(12)]

    report = evaluate_track_record(runs, _rising_prices(2))  # almost no prices

    assert report.n_evaluated < 12
    assert report.bias_variance.n == 12
    assert report.bias_variance.is_degenerate is True


# ── A4: the personality cohorts ──────────────────────────────────────────────

# The real distribution over the 12 stored runs: four cohorts never bought once.
_REAL_SHAPE = {
    "cautious_investor":   ["SELL"] * 12,
    "methodical_investor": ["SELL"] * 5 + ["HOLD"] * 7,
    "panic_seller":        ["SELL"] * 7 + ["HOLD"] * 5,
    "whale_accumulator":   ["BUY"] + ["SELL"] * 6 + ["HOLD"] * 5,
    "speculator":          ["BUY"] * 3 + ["SELL"] * 2 + ["HOLD"] * 7,
    "fomo_trader":         ["BUY"] * 8 + ["SELL"] + ["HOLD"] * 3,
}


def _real_runs() -> list[SimulationRunRecord]:
    return [
        _run(i, "bullish", {a: actions[i] for a, actions in _REAL_SHAPE.items()})
        for i in range(12)
    ]


def test_a_single_action_cohort_is_flagged() -> None:
    """`cautious_investor` sold in all 12 runs — it stopped reading its inputs."""
    report = evaluate_track_record(_real_runs(), _rising_prices(12))

    cautious = next(
        a for a in report.archetype_variance if a.archetype == "cautious_investor"
    )
    assert cautious.n == 12
    assert cautious.distinct_actions == 1
    assert cautious.dominant_action == "SELL"
    assert cautious.is_degenerate is True
    assert "cautious_investor" in report.degenerate_archetypes


def test_responsive_cohorts_are_not_flagged() -> None:
    report = evaluate_track_record(_real_runs(), _rising_prices(12))

    assert report.degenerate_archetypes == ["cautious_investor"]


def test_every_cohort_in_the_payload_is_reported() -> None:
    report = evaluate_track_record(_real_runs(), _rising_prices(12))

    assert {a.archetype for a in report.archetype_variance} == set(_REAL_SHAPE)
    assert all(a.n == 12 for a in report.archetype_variance)


def test_runs_without_a_payload_yield_no_archetype_rows() -> None:
    """Older rows predate the decisions being persisted — silence, not a crash."""
    report = evaluate_track_record(
        [_run(i, "bullish") for i in range(12)], _rising_prices(12)
    )

    assert report.archetype_variance == []


@pytest.mark.parametrize(
    "broken",
    [
        {"market_pressure": {}},                                   # no decisions
        {"market_pressure": {"decisions": None}},                  # null decisions
        {"market_pressure": {"decisions": ["not-a-dict"]}},        # wrong shape
        {"market_pressure": {"decisions": [{"action": "BUY"}]}},   # no archetype
        {"market_pressure": {"decisions": [{"personality_type": "x"}]}},  # no action
        {},                                                        # empty payload
    ],
)
def test_a_truncated_payload_is_skipped_rather_than_raising(broken: dict) -> None:
    runs = [_run(i, "bullish") for i in range(12)]
    for record in runs:
        record.payload = broken

    report = evaluate_track_record(runs, _rising_prices(12))

    assert report.archetype_variance == []


def test_cohort_actions_are_case_normalized() -> None:
    runs = [
        _run(i, "bullish", {"cautious_investor": "sell" if i % 2 else "SELL"})
        for i in range(12)
    ]

    report = evaluate_track_record(runs, _rising_prices(12))

    cautious = report.archetype_variance[0]
    assert cautious.distinct_actions == 1, "'sell' and 'SELL' are one action"
    assert cautious.is_degenerate is True
