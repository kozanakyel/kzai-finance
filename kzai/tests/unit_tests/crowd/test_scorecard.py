"""The scorecard counts calls by sign, leaves neutral days out of the hit rate,
and says whether a call repeated its own day — free tier, pure."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from app.crowd.models import CrowdRunRecord
from app.evaluation.crowd_record import CrowdTrackRecord
from app.evaluation.scorecard import score_crowd
from app.finance.models import MarketMakerBook
from app.market.models import DailyPrice

pytestmark = pytest.mark.free
POP, SYM = "crowd-v3", "BTCUSDT"
D0 = date(2026, 10, 1)


def _price(d: date, c: float) -> DailyPrice:
    return DailyPrice(date=d, open=c, high=c, low=c, close=c, volume=1, price_change_pct=0, volatility=0)


def _run(d: date, close: float, verdict: str, hour: int = 3, mode: str = "replay") -> CrowdRunRecord:
    return CrowdRunRecord(population_id=POP, symbol=SYM, simulation_date=d, generated_at=datetime(d.year, d.month, d.day, hour),
                          mode=mode, close=close, verdict=verdict, verdict_margin=0.01, market_maker=MarketMakerBook())


def test_directional_calls_are_scored_by_sign_with_no_band() -> None:
    closes = [100.0, 101.0, 100.5, 100.9, 98.0, 98.4]          # D0..D5
    days = [D0 + timedelta(days=i) for i in range(len(closes))]
    prices = [_price(d, c) for d, c in zip(days, closes)]
    runs = [
        _run(days[1], 101.0, "bullish"),   # day green, next red (-0.50%): wrong, followed the day
        _run(days[2], 100.5, "bearish"),   # day red, next green (+0.40%): wrong, followed the day
        _run(days[3], 100.9, "bearish"),   # day green, next red (-2.87%): right, against the day
        _run(days[4], 98.0, "neutral"),    # next +0.41%: flat inside the band, not a call
        _run(days[5], 98.4, "bullish"),    # no next close yet: not scored
    ]
    card = score_crowd(runs, prices)
    assert card.days_scored == 4
    assert (card.first_day, card.last_day) == (days[1], days[4])
    d = card.directional
    assert (d.n, d.hits) == (3, 1)
    assert (d.bullish.n, d.bullish.hits, d.bearish.n, d.bearish.hits) == (1, 0, 2, 1)
    assert (d.followed_the_day, d.against_the_day, d.against_the_day_hits) == (2, 1, 1)
    assert (card.neutral.n, card.neutral.flat) == (1, 1)
    assert card.calls == {"bullish": 1, "bearish": 2, "neutral": 1}
    assert [x.hit for x in card.days] == [False, False, True, None]
    assert d.avg_move_when_right_pct == pytest.approx(2.87, abs=0.01)


def test_a_rerun_day_counts_once_by_its_newest_run_and_money_comes_from_the_record() -> None:
    days = [D0, D0 + timedelta(days=1), D0 + timedelta(days=2)]
    prices = [_price(d, c) for d, c in zip(days, (100.0, 102.0, 103.0))]
    runs = [_run(days[1], 102.0, "bearish", hour=3), _run(days[1], 102.0, "bullish", hour=9, mode="live")]
    record = CrowdTrackRecord(population_id=POP, symbol=SYM, n_runs=2, n_days_scored=1, first_day=days[1], last_day=days[1],
                              crowd_pnl_pct=-1.5, buy_and_hold_pct=-3.0, mm_pnl_usd=12.0)
    card = score_crowd(runs, prices, record)
    assert (card.directional.n, card.directional.hits) == (1, 1)
    assert card.mode_counts == {"live": 1}
    assert (card.money.crowd_pnl_pct, card.money.hold_pct, card.money.mm_pnl_usd) == (-1.5, -3.0, 12.0)


def test_no_runs_is_an_empty_card() -> None:
    card = score_crowd([], [])
    assert card.days_scored == 0 and card.directional.n == 0 and card.money.crowd_pnl_pct is None


def test_the_note_beside_a_call_never_changes_how_it_is_scored() -> None:
    days = [D0, D0 + timedelta(days=1), D0 + timedelta(days=2)]
    prices = [_price(d, c) for d, c in zip(days, (100.0, 102.0, 103.0))]
    runs = [_run(days[0], 100.0, "bearish"), _run(days[1], 102.0, "bullish")]
    record = CrowdTrackRecord(population_id=POP, symbol=SYM, n_runs=2, n_days_scored=2, first_day=days[0], last_day=days[1],
                              own_verdicts={days[0]: "neutral"})
    plain, noted = score_crowd(runs, prices), score_crowd(runs, prices, record)
    assert [d.own_verdict for d in noted.days] == ["neutral", None]
    assert [d.own_verdict for d in plain.days] == [None, None]
    assert [d.verdict for d in noted.days] == ["bearish", "bullish"]
    assert noted.directional == plain.directional and noted.calls == plain.calls
