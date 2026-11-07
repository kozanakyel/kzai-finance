"""The crowd's day boundary (00:00 UTC daily close) — free tier."""
from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.market.calendar import run_mode, settled_day

IST = ZoneInfo("Europe/Istanbul")


def test_the_scheduled_runs_target_the_day_that_just_closed() -> None:
    # 03:17 and 04:17 Istanbul on 10-02 are 00:17 / 01:17 UTC: 10-01 has closed.
    assert settled_day(datetime(2026, 10, 2, 3, 17, tzinfo=IST)) == date(2026, 10, 1)
    assert settled_day(datetime(2026, 10, 2, 4, 17, tzinfo=IST)) == date(2026, 10, 1)


def test_the_boundary_is_utc_midnight_not_istanbul_midnight() -> None:
    # 01:00 Istanbul on 10-02 is still 10-01 in UTC: 10-01's bar is open.
    assert settled_day(datetime(2026, 10, 2, 1, 0, tzinfo=IST)) == date(2026, 9, 30)
    assert settled_day(datetime(2026, 10, 1, 23, 59, 59, tzinfo=timezone.utc)) == date(2026, 9, 30)
    assert settled_day(datetime(2026, 10, 2, 0, 0, tzinfo=timezone.utc)) == date(2026, 10, 1)


def test_a_naive_time_is_read_as_utc() -> None:
    assert settled_day(datetime(2026, 10, 2, 0, 17)) == date(2026, 10, 1)


def test_live_is_the_day_that_just_closed_and_older_days_are_replays() -> None:
    now = datetime(2026, 10, 2, 0, 17, tzinfo=timezone.utc)
    assert run_mode(date(2026, 10, 1), now) == "live"
    assert run_mode(date(2026, 9, 30), now) == "replay"
    # a still-open day is not a replay (the runner refuses it; a manual run is labelled live)
    assert run_mode(date(2026, 10, 2), now) == "live"
