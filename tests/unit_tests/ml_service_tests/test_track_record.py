"""evaluate_track_record — hit rate, calibration, and the baselines it must beat.

Pure synthetic fixtures: no database, no LLM, no cost. Prices are built so every
expected hit rate below is countable by hand.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest

from ai.ml.track_record import band_direction, evaluate_track_record
from core.domain.entities import DailyPrice
from core.domain.evaluation import MIN_CREDIBLE_SAMPLE
from core.domain.simulation_record import SimulationRunRecord

START = date(2026, 6, 1)
ENGINE = "phase3a-ws4"


def _price(day_offset: int, close: float) -> DailyPrice:
    return DailyPrice(
        date=START + timedelta(days=day_offset),
        open=close, high=close, low=close, close=close,
        volume=1.0, buy_volume=0.5, sell_volume=0.5,
        price_change_pct=0.0, volatility=0.0, buy_sell_ratio=1.0,
    )


def _prices(closes: list[float]) -> list[DailyPrice]:
    return [_price(i, c) for i, c in enumerate(closes)]


def _run(
    day_offset: int,
    bias: str,
    confidence: float = 0.5,
    ml_prediction: str | None = "NEUTRAL",
    engine: str = ENGINE,
    generated_at: datetime | None = None,
    medium_bias: str | None = None,
) -> SimulationRunRecord:
    return SimulationRunRecord(
        run_id=uuid4(),
        symbol="TESTUSDT",
        simulation_date=START + timedelta(days=day_offset),
        generated_at=generated_at or datetime(2026, 6, 1 + day_offset, 12, 0, 0),
        engine_version=engine,
        final_short_term_bias=bias,
        final_medium_term_bias=medium_bias if medium_bias is not None else bias,
        final_confidence=confidence,
        total_buy_pressure=0.4, total_sell_pressure=0.3, total_hold_percentage=0.3,
        weighted_capital_flow=0.1, dominant_emotion="greed", net_market_bias="bullish",
        ml_prediction=ml_prediction,
    )


# closes: +5%, -5%, +0.5%, +5%, -5%  -> realized UP, DOWN, NEUTRAL, UP, DOWN
CLOSES = [100.0, 105.0, 99.75, 100.25, 105.26, 100.0]


def test_hit_rate_counts_exactly() -> None:
    runs = [
        _run(0, "bullish"),   # realized UP      -> hit
        _run(1, "bearish"),   # realized DOWN    -> hit
        _run(2, "neutral"),   # realized NEUTRAL -> hit
        _run(3, "bearish"),   # realized UP      -> miss
        _run(4, "neutral"),   # realized DOWN    -> miss
    ]
    report = evaluate_track_record(runs, _prices(CLOSES))

    assert report.n_evaluated == 5
    assert report.hit_rate == pytest.approx(3 / 5)
    # Realized-NEUTRAL day (offset 2) drops out of the directional figure.
    assert report.n_directional == 4
    assert report.directional_hit_rate == pytest.approx(2 / 4)


def test_bias_breakdown_splits_by_what_was_predicted() -> None:
    runs = [_run(0, "bullish"), _run(1, "bearish"), _run(3, "bullish")]
    report = evaluate_track_record(runs, _prices(CLOSES))

    by_bias = {row.bias: row for row in report.bias_breakdown}
    assert (by_bias["bullish"].n, by_bias["bullish"].hits) == (2, 2)
    assert by_bias["bearish"].hit_rate == pytest.approx(1.0)
    # A bias that was never predicted has no rate — not a zero.
    assert by_bias["neutral"].n == 0
    assert by_bias["neutral"].hit_rate is None


def test_empty_input_reports_none_not_zero() -> None:
    report = evaluate_track_record([], [])
    assert report.n_evaluated == 0
    assert report.hit_rate is None
    assert report.directional_hit_rate is None
    assert report.baselines.xgboost is None
    assert report.is_statistically_credible is False


def test_small_sample_is_flagged_as_not_credible() -> None:
    report = evaluate_track_record([_run(0, "bullish")], _prices(CLOSES))
    assert report.n_evaluated < MIN_CREDIBLE_SAMPLE
    assert report.is_statistically_credible is False


# ── Calibration ──────────────────────────────────────────────────────────────

def test_confidence_buckets_place_runs_and_leave_gaps_null() -> None:
    runs = [_run(0, "bullish", confidence=0.45), _run(1, "bearish", confidence=0.95)]
    report = evaluate_track_record(runs, _prices(CLOSES))

    buckets = {(b.lower, b.upper): b for b in report.calibration}
    assert buckets[(0.4, 0.6)].n == 1
    assert buckets[(0.8, 1.0)].n == 1
    empty = buckets[(0.0, 0.2)]
    assert (empty.n, empty.observed_accuracy, empty.mean_confidence) == (0, None, None)


def test_perfect_confidence_lands_in_the_closed_top_bucket() -> None:
    report = evaluate_track_record([_run(0, "bullish", confidence=1.0)], _prices(CLOSES))
    top = report.calibration[-1]
    assert (top.lower, top.upper) == (0.8, 1.0)
    assert top.n == 1
    assert top.observed_accuracy == pytest.approx(1.0)


# ── Baselines ────────────────────────────────────────────────────────────────

def test_baselines_score_on_the_identical_day_set() -> None:
    runs = [
        _run(0, "bullish", ml_prediction="UP"),      # realized UP
        _run(1, "bullish", ml_prediction="UP"),      # realized DOWN
        _run(3, "bullish", ml_prediction="DOWN"),    # realized UP
    ]
    report = evaluate_track_record(runs, _prices(CLOSES))

    assert report.hit_rate == pytest.approx(2 / 3)
    # XGBoost said UP,UP,DOWN against realized UP,DOWN,UP -> only day 0 hits.
    assert report.baselines.xgboost == pytest.approx(1 / 3)
    assert report.baselines.always_up == pytest.approx(2 / 3)  # 2 of 3 realized UP
    # All three baselines share the simulation's denominator.
    assert len(report.days) == 3
    assert report.baselines.xgboost_n == 3


def test_runs_without_an_ml_prediction_are_excluded_from_the_xgboost_baseline() -> None:
    """A NULL prediction is no forecast — never scored as a NEUTRAL call.

    Regression for the numeric-engine rows: they stored a fabricated "NEUTRAL"
    (the `SimulationContext` placeholder), so the XGBoost baseline for
    `engine-numeric-v1`/`v2` measured an always-NEUTRAL forecaster instead of the
    model. Those rows now store NULL, and NULL is dropped from the denominator.
    """
    runs = [
        _run(0, "bullish", ml_prediction="UP"),      # realized UP    -> ML hit
        _run(1, "bullish", ml_prediction=None),      # realized DOWN  -> no call
        _run(2, "neutral", ml_prediction=None),      # realized NEUTRAL -> no call
    ]
    report = evaluate_track_record(runs, _prices(CLOSES))

    # Scored on the one day that carried a prediction, not on all three.
    assert report.baselines.xgboost_n == 1
    assert report.baselines.xgboost == pytest.approx(1.0)
    # The other baselines keep the full evaluated set.
    assert report.n_evaluated == 3
    assert report.baselines.always_up == pytest.approx(1 / 3)
    # Had NULL been counted as a NEUTRAL call it would have hit day 2 and the
    # rate would be 2/3 on a denominator of 3.
    assert report.baselines.xgboost != pytest.approx(2 / 3)


def test_xgboost_baseline_is_none_when_no_run_carried_a_prediction() -> None:
    """Nothing measured means None — a fabricated 0.0 reads as 'always wrong'."""
    runs = [_run(0, "bullish", ml_prediction=None), _run(1, "bearish", ml_prediction=None)]
    report = evaluate_track_record(runs, _prices(CLOSES))

    assert report.baselines.xgboost is None
    assert report.baselines.xgboost_n == 0
    # The simulation itself is still fully scored.
    assert report.n_evaluated == 2
    assert report.hit_rate == pytest.approx(1.0)


def test_persistence_skips_days_without_a_prior_close_and_reports_it() -> None:
    # Day 0 has no close one horizon earlier, so persistence cannot score it.
    runs = [_run(0, "bullish"), _run(1, "bearish"), _run(2, "neutral")]
    report = evaluate_track_record(runs, _prices(CLOSES))

    assert report.n_evaluated == 3
    assert report.baselines.persistence_n == 2
    # Prior moves into days 1,2: UP then DOWN. Realized: DOWN then NEUTRAL. 0 hits.
    assert report.baselines.persistence == pytest.approx(0.0)


# ── Policies ─────────────────────────────────────────────────────────────────

def test_latest_run_wins_when_a_day_has_two_disagreeing_runs() -> None:
    """Mirrors the real 2026-07-19 pair, where two stored runs disagreed."""
    early = _run(0, "bearish", generated_at=datetime(2026, 6, 1, 9, 0, 0))
    late = _run(0, "bullish", generated_at=datetime(2026, 6, 1, 18, 0, 0))
    prices = _prices(CLOSES)  # day 0 realized UP

    latest = evaluate_track_record([early, late], prices)
    assert latest.n_evaluated == 1
    assert latest.n_runs_superseded == 1
    assert latest.hit_rate == pytest.approx(1.0)  # the later, bullish run

    every = evaluate_track_record([early, late], prices, latest_run_only=False)
    assert every.n_evaluated == 2
    assert every.n_runs_superseded == 0
    assert every.hit_rate == pytest.approx(0.5)


def test_only_the_newest_engine_is_scored_by_default() -> None:
    old = _run(0, "bearish", engine="phase2-mvp",
               generated_at=datetime(2026, 6, 1, 9, 0, 0))
    new = _run(1, "bearish", engine=ENGINE,
               generated_at=datetime(2026, 6, 2, 9, 0, 0))
    report = evaluate_track_record([old, new], _prices(CLOSES))

    assert report.engine_versions == [ENGINE]
    assert report.n_runs_available == 2
    assert report.n_runs_excluded_by_engine == 1
    assert report.n_evaluated == 1


def test_engine_can_be_pinned_or_mixed_explicitly() -> None:
    old = _run(0, "bullish", engine="phase2-mvp",
               generated_at=datetime(2026, 6, 1, 9, 0, 0))
    new = _run(1, "bearish", engine=ENGINE,
               generated_at=datetime(2026, 6, 2, 9, 0, 0))
    prices = _prices(CLOSES)

    pinned = evaluate_track_record([old, new], prices, engine_version="phase2-mvp")
    assert pinned.engine_versions == ["phase2-mvp"]
    assert pinned.n_evaluated == 1

    mixed = evaluate_track_record([old, new], prices, all_engines=True)
    assert sorted(mixed.engine_versions) == sorted(["phase2-mvp", ENGINE])
    assert mixed.n_runs_excluded_by_engine == 0
    assert mixed.n_evaluated == 2


# ── Horizon, threshold, missing data ─────────────────────────────────────────

def test_horizon_two_scores_against_the_later_close() -> None:
    # closes[0]=100 -> closes[2]=99.75 over 2 days: -0.25% -> NEUTRAL
    report = evaluate_track_record([_run(0, "neutral")], _prices(CLOSES), horizon_days=2)
    assert report.n_evaluated == 1
    assert report.days[0].realized == "NEUTRAL"
    assert report.hit_rate == pytest.approx(1.0)


def test_threshold_override_rebands_the_same_move() -> None:
    runs = [_run(2, "neutral")]  # +0.5% move
    prices = _prices(CLOSES)

    assert evaluate_track_record(runs, prices).days[0].realized == "NEUTRAL"
    tight = evaluate_track_record(runs, prices, threshold_pct=0.1)
    assert tight.days[0].realized == "UP"
    assert tight.hit_rate == pytest.approx(0.0)


def test_run_without_a_realized_close_is_skipped_and_counted() -> None:
    # Offset 5 is the last close, so its next-day price does not exist yet.
    report = evaluate_track_record([_run(0, "bullish"), _run(5, "bullish")],
                                   _prices(CLOSES))
    assert report.n_evaluated == 1
    assert report.n_skipped_no_realized_price == 1


def test_missing_anchor_price_falls_back_to_the_stored_latest_price() -> None:
    run = _run(0, "bullish")
    run.latest_price = 100.0
    prices_without_day_zero = _prices(CLOSES)[1:]

    report = evaluate_track_record([run], prices_without_day_zero)
    assert report.n_evaluated == 1
    assert report.days[0].pct_change == pytest.approx(5.0)


@pytest.mark.parametrize(
    "pct, expected",
    [(1.5, "UP"), (-1.5, "DOWN"), (0.5, "NEUTRAL"), (1.0, "NEUTRAL"), (-1.0, "NEUTRAL")],
)
def test_banding_boundaries_are_exclusive(pct: float, expected: str) -> None:
    assert band_direction(pct, 1.0) == expected


def test_bias_field_medium_scores_the_medium_term_verdict() -> None:
    # Short says bearish (a miss vs the +5% move); medium says bullish (a hit).
    runs = [_run(0, "bearish", medium_bias="bullish")]
    short = evaluate_track_record(runs, _prices(CLOSES), bias_field="short")
    medium = evaluate_track_record(runs, _prices(CLOSES), bias_field="medium")

    assert short.bias_field == "short"
    assert short.hit_rate == pytest.approx(0.0)
    assert medium.bias_field == "medium"
    assert medium.hit_rate == pytest.approx(1.0)
    assert medium.days[0].predicted_bias == "bullish"


def test_bias_field_medium_with_weekly_horizon() -> None:
    # 100 -> 106 over 5 days: the 5-day horizon realizes UP even though the
    # first next-day move is DOWN. The medium verdict is judged on the former.
    closes = [100.0, 98.0, 99.0, 101.0, 103.0, 106.0]
    runs = [_run(0, "bearish", medium_bias="bullish")]
    report = evaluate_track_record(
        runs, _prices(closes), horizon_days=5, bias_field="medium"
    )
    assert report.n_evaluated == 1
    assert report.days[0].realized == "UP"
    assert report.hit_rate == pytest.approx(1.0)


def test_bias_field_rejects_unknown_values() -> None:
    with pytest.raises(ValueError):
        evaluate_track_record([], [], bias_field="long")
