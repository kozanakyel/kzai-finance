"""build_weekly_digest — the weekly view over stored runs.

Pure synthetic fixtures, zero cost. The digest must add no scoring rule of its
own: every rate it quotes comes from evaluate_track_record, so these tests focus
on the windowing, the pending/missed accounting, and the week-level move.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest

from ai.ml.weekly_digest import build_weekly_digest
from core.domain.entities import DailyPrice
from core.domain.simulation_record import SimulationRunRecord

START = date(2026, 6, 1)
ENGINE = "phase3b-horizons"


def _price(day_offset: int, close: float) -> DailyPrice:
    return DailyPrice(
        date=START + timedelta(days=day_offset),
        open=close, high=close, low=close, close=close,
        volume=1.0, buy_volume=0.5, sell_volume=0.5,
        price_change_pct=0.0, volatility=0.0, buy_sell_ratio=1.0,
    )


def _run(
    day_offset: int,
    bias: str,
    medium_bias: str | None = None,
    engine: str = ENGINE,
) -> SimulationRunRecord:
    return SimulationRunRecord(
        run_id=uuid4(),
        symbol="TESTUSDT",
        simulation_date=START + timedelta(days=day_offset),
        generated_at=datetime(2026, 6, 1 + day_offset, 12, 0, 0),
        engine_version=engine,
        final_short_term_bias=bias,
        final_medium_term_bias=medium_bias if medium_bias is not None else bias,
        final_confidence=0.5,
        total_buy_pressure=0.4, total_sell_pressure=0.3, total_hold_percentage=0.3,
        weighted_capital_flow=0.1, dominant_emotion="greed", net_market_bias="bullish",
        ml_prediction="NEUTRAL",
    )


# Offsets 0..7. Day 0 -> 1 is +5% (UP), day 1 -> 2 is -5% (DOWN), the rest flat.
CLOSES = [100.0, 105.0, 99.75, 99.8, 99.9, 100.0, 100.1, 100.2]


def test_digest_windows_and_scores_the_week() -> None:
    runs = [
        _run(0, "bullish"),   # next day +5%  -> hit
        _run(1, "bullish"),   # next day -5%  -> miss
        _run(2, "neutral"),   # flat          -> hit
    ]
    prices = [_price(i, c) for i, c in enumerate(CLOSES)]
    digest = build_weekly_digest(runs, prices, week_ending=START + timedelta(days=6))

    assert digest.week_start == START
    assert len(digest.days) == 3
    assert digest.n_missed_days == 4
    assert [d.short_hit for d in digest.days] == [True, False, True]
    assert digest.short_report is not None
    assert digest.short_report.hit_rate == pytest.approx(2 / 3)
    # close(week_end)=100.1 vs close(week_start)=100.0 -> +0.1% NEUTRAL
    assert digest.week_realized == "NEUTRAL"


def test_runs_outside_the_window_and_other_engines_are_excluded() -> None:
    runs = [
        _run(0, "bullish"),
        _run(0, "bearish", engine="old-engine"),   # other engine, same day
        _run(7, "bullish"),                        # outside the 7-day window
    ]
    prices = [_price(i, c) for i, c in enumerate(CLOSES)]
    digest = build_weekly_digest(
        runs, prices, week_ending=START + timedelta(days=6), engine_version=ENGINE
    )
    assert len(digest.days) == 1
    assert digest.days[0].short_bias == "bullish"


def test_unrealized_days_are_pending_not_scored() -> None:
    # Only one close exists: nothing after the run day, so no outcome yet.
    runs = [_run(0, "bullish", medium_bias="bearish")]
    prices = [_price(0, 100.0)]
    digest = build_weekly_digest(runs, prices, week_ending=START + timedelta(days=6))

    row = digest.days[0]
    assert row.next_day_pct is None
    assert row.short_hit is None
    assert row.medium_bias == "bearish"
    assert digest.short_report is not None
    assert digest.short_report.n_evaluated == 0
    assert digest.short_report.n_skipped_no_realized_price == 1
    assert digest.medium_report is not None
    assert digest.medium_report.n_evaluated == 0
    assert digest.week_pct is None


def test_medium_report_scores_at_the_7_day_horizon() -> None:
    # 100 -> 107 over 7 days (UP) while day 1 is a -5% DOWN day: the medium
    # verdict must be judged on the week, not on tomorrow.
    closes = [100.0, 95.0, 96.0, 98.0, 100.0, 103.0, 105.0, 107.0]
    runs = [_run(0, "bearish", medium_bias="bullish")]
    prices = [_price(i, c) for i, c in enumerate(closes)]
    digest = build_weekly_digest(runs, prices, week_ending=START + timedelta(days=6))

    assert digest.medium_report is not None
    assert digest.medium_report.horizon_days == 7
    assert digest.medium_report.bias_field == "medium"
    assert digest.medium_report.n_evaluated == 1
    assert digest.medium_report.hit_rate == pytest.approx(1.0)
    # The short report judged the same day against tomorrow's -5% instead: the
    # bearish short call hits while the bullish medium call also hits — the two
    # reports answer different questions about the same run.
    assert digest.short_report is not None
    assert digest.short_report.horizon_days == 1
    assert digest.short_report.hit_rate == pytest.approx(1.0)


def test_empty_week_is_all_missed_days() -> None:
    digest = build_weekly_digest([], [], week_ending=START + timedelta(days=6))
    assert digest.days == []
    assert digest.n_missed_days == 7
    assert digest.short_report is None
    assert digest.medium_report is None
