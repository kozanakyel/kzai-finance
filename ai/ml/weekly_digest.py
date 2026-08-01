"""Builds the weekly evaluation digest from stored runs and prices.

Pure and free, like ``track_record``: no DB or LLM I/O, so the ``weekly-report``
CLI, a Streamlit page and a synthetic-fixture unit test all share one code path.

The weekly process this supports: the daily cron keeps collecting runs; once a
week the digest scores the week that just closed. It deliberately reuses
``evaluate_track_record`` for every rate it quotes — the digest adds a weekly
*view*, never a second scoring rule:

* short-term verdicts are judged at a 1-day horizon, day by day;
* medium-term verdicts are judged at a 7-day horizon, which means the current
  week's medium calls are still pending — they resolve in next week's digest and
  are reported as "not yet scoreable" rather than dropped or guessed.

Day rows carry both stored biases side by side with ``None`` outcomes until the
market realizes them; a calendar day with no stored run is counted in
``n_missed_days`` because a silent gap in an append-only, no-backfill log is a
fact the reader needs, not a detail to absorb.
"""
from __future__ import annotations

from datetime import date, timedelta

from core.domain.entities import DailyPrice
from core.domain.evaluation import WeeklyDayRow, WeeklyDigest
from core.domain.simulation_record import SimulationRunRecord
from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.track_record import band_direction, evaluate_track_record

WEEK_DAYS = 7


def build_weekly_digest(
    simulations: list[SimulationRunRecord],
    prices: list[DailyPrice],
    week_ending: date,
    engine_version: str | None = None,
    threshold_pct: float | None = None,
) -> WeeklyDigest:
    """Digest the seven calendar days ending on ``week_ending`` (inclusive).

    ``simulations`` and ``prices`` may cover any range — the digest windows them
    itself so callers can pass exactly what ``evaluate`` already fetches.
    ``engine_version`` of None means the newest version present, mirroring
    ``evaluate_track_record``'s segmentation default.
    """
    threshold = (
        FeatureEngineer.DIRECTION_THRESHOLD if threshold_pct is None else threshold_pct
    )
    week_start = week_ending - timedelta(days=WEEK_DAYS - 1)
    symbol = simulations[0].symbol if simulations else ""

    in_window = [
        r for r in simulations if week_start <= r.simulation_date <= week_ending
    ]
    # Default engine resolves WITHIN the window: right after a version bump the
    # globally-newest engine has no rows in a past week, and an all-runs default
    # would score an empty digest against a week that has perfectly good data.
    # Among in-window runs the LLM chain is preferred over the numeric forecast
    # (`engine-numeric-*`): the daily cron runs the numeric step last, so a
    # plain newest-run rule would silently make every weekly digest score the
    # secondary engine instead of the flagship one.
    if engine_version is None and in_window:
        llm_in_window = [
            r for r in in_window if not r.engine_version.startswith("engine-numeric")
        ]
        pool = llm_in_window or in_window
        engine_version = max(pool, key=lambda r: r.generated_at).engine_version

    week_runs = [r for r in in_window if r.engine_version == engine_version]

    # Latest run per day, matching the evaluator's policy 2.
    by_date: dict[date, SimulationRunRecord] = {}
    for record in week_runs:
        current = by_date.get(record.simulation_date)
        if current is None or record.generated_at > current.generated_at:
            by_date[record.simulation_date] = record

    close_by_date = {p.date: p.close for p in prices}

    days: list[WeeklyDayRow] = []
    for day, record in sorted(by_date.items()):
        anchor = close_by_date.get(day) or record.latest_price or None
        future = close_by_date.get(day + timedelta(days=1))
        pct: float | None = None
        realized: str | None = None
        hit: bool | None = None
        if anchor and future is not None:
            pct = (future - anchor) / anchor * 100
            realized = band_direction(pct, threshold)
            predicted = {"bullish": "UP", "bearish": "DOWN", "neutral": "NEUTRAL"}.get(
                record.final_short_term_bias.strip().lower(), "NEUTRAL"
            )
            hit = predicted == realized
        days.append(
            WeeklyDayRow(
                simulation_date=day,
                short_bias=record.final_short_term_bias,
                medium_bias=record.final_medium_term_bias,
                confidence=record.final_confidence,
                next_day_pct=pct,
                next_day_realized=realized,
                short_hit=hit,
            )
        )

    week_open = close_by_date.get(week_start)
    week_close = close_by_date.get(week_ending)
    week_pct: float | None = None
    week_realized: str | None = None
    if week_open and week_close is not None:
        week_pct = (week_close - week_open) / week_open * 100
        week_realized = band_direction(week_pct, threshold)

    week_records = list(by_date.values())
    short_report = (
        evaluate_track_record(
            week_records,
            prices,
            horizon_days=1,
            threshold_pct=threshold,
            engine_version=engine_version,
            bias_field="short",
        )
        if week_records
        else None
    )
    medium_report = (
        evaluate_track_record(
            week_records,
            prices,
            horizon_days=WEEK_DAYS,
            threshold_pct=threshold,
            engine_version=engine_version,
            bias_field="medium",
        )
        if week_records
        else None
    )

    return WeeklyDigest(
        symbol=symbol,
        week_start=week_start,
        week_end=week_ending,
        engine_version=engine_version,
        days=days,
        n_missed_days=WEEK_DAYS - len(days),
        week_pct=week_pct,
        week_realized=week_realized,
        short_report=short_report,
        medium_report=medium_report,
    )
