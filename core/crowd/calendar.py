"""The crowd's day boundary: a day is simulated once its daily bar has closed.

Binance and yfinance's BTC-USD both cut the daily candle at 00:00 UTC — 03:00 in
Istanbul all year (UTC+3, no daylight saving since 2016). Until 2026-09-30 the
daily cron ran at 18:07 Istanbul, so the crowd priced a bar that was ~63% done
and a later replay of the same day saw a different close (09-28: -1.81% live,
-1.19% settled). Since then the cron runs after the close and targets the day
that just closed, so a live run and a replay read the same bar.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def settled_day(now: datetime | None = None) -> date:
    """The most recent day whose daily bar has closed at ``now`` (default: the current time).

    A naive ``now`` is read as UTC.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).date() - timedelta(days=1)


def run_mode(day: date, now: datetime | None = None) -> str:
    """``live`` for the day that just closed, ``replay`` for anything older.

    A day still open is also ``live`` — the scheduled runner refuses those, so this
    only labels a manual intraday run honestly as not a replay.
    """
    return "live" if day >= settled_day(now) else "replay"


__all__ = ["run_mode", "settled_day"]
