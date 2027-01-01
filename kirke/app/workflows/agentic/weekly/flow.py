"""The weekly issue: drafted by itself every Sunday, published only when the owner says so.

The week is Sunday to Saturday, the last full one before the run. The worker starts the run on
Sunday from ``weekly_hour_utc`` once, if no run exists for that week; the owner can start one
by hand (``main.py weekly``). The draft goes to R2 under an unlisted address and the owner gets a
mail with the link; ``main.py publish <run>`` makes it issue N on kirkeai.org/weekly.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.config.settings import settings
from app.infra.db.models import Run
from app.infra.db.session import session
from app.workflows.agentic.common import execute, open_run
from app.runtime.state import RunState
from app.shared.clock import today, utcnow

# Issue 1 was made before the agents existed; these are the conditions it left for issue 2 to check.
ISSUE_1_WATCH = [
    "Forced selling: from the 14 November close, a 3% fall would make 17 simulated people sell about $207,000 and a "
    "5% fall 18 people about $216,000, with no forced buyer in any scenario. Did the crowd's standing orders sell as the book said?",
    "The 200-week average, about $67,984 on 14 November: did BTC close the week above it or below it?",
]


def last_full_week(day: date) -> tuple[date, date]:
    """The Sunday-to-Saturday week that ended before ``day``."""
    back = (day.weekday() - 5) % 7 or 7          # Saturday is 5
    end = day - timedelta(days=back)
    return end - timedelta(days=6), end


async def previous_watch(before: date) -> tuple[int | None, list[str]]:
    """The watch list of the latest weekly issue before this week, and its number when published."""
    async with session() as db:
        row = (await db.execute(select(Run).where(Run.kind == "weekly", Run.status.in_(("published", "draft")),
                                                  Run.window_end < before).order_by(Run.window_end.desc()).limit(1))).scalar_one_or_none()
    if row is None or not row.output:
        return 1, ISSUE_1_WATCH
    return row.issue_number, list((row.output.get("publication") or {}).get("watch") or [])


def weekly_task(state: RunState, previous_number: int | None, watch: list[str]) -> str:
    stored = state.stored_days
    live = [d["run"]["simulation_date"] for d in state.days if d["run"].get("mode") == "live"]
    lines = [f"Weekly issue for the week {state.window_start} to {state.window_end} (Sunday to Saturday). Today is {state.today} (UTC).",
             "The issue gets its number when the owner publishes it.",
             f"KZAI's stored days run from {stored[0] if stored else 'none'} to {stored[-1] if stored else 'none'}"
             + (f"; live days from {live[0]}." if live else ".")]
    if watch:
        label = f"issue {previous_number}" if previous_number else "the previous issue"
        lines.append(f"The watch list {label} left for this week. Check each one and say plainly whether it held:")
        lines += [f"- {w}" for w in watch]
    if state.instructions:
        lines.append(f"The owner's words for this issue: {state.instructions}")
    lines.append("Work as the weekly-issue skill says. Assess first: tier weekly_issue, the window above, all seven desks.")
    return "\n".join(lines)


async def run_weekly(start: date | None = None, end: date | None = None, *, instructions: str | None = None,
                     form: str | None = None, store=None) -> dict[str, Any]:
    if start is None or end is None:
        start, end = last_full_week(today())
    if (form or settings.weekly_form) == "letter":
        from app.workflows.agentic.weekly.letter import run_weekly_letter

        return await run_weekly_letter(start, end, instructions=instructions, store=store)
    state = await open_run("weekly", window_start=start, window_end=end, instructions=instructions, store=store)
    number, watch = await previous_watch(start)
    return await execute(state, weekly_task(state, number, watch))


async def run_if_due(now: datetime | None = None) -> dict[str, Any] | None:
    """Start this week's issue on the scheduled day and hour, once."""
    now = now or utcnow()
    if not settings.weekly_auto or now.weekday() != settings.weekly_weekday or now.hour < settings.weekly_hour_utc:
        return None
    start, end = last_full_week(now.date())
    if end < date.fromisoformat(settings.weekly_first_end):
        return None
    async with session() as db:
        exists = await db.scalar(select(Run.id).where(Run.kind == "weekly", Run.window_end == end).limit(1))
    if exists:
        return None
    return await run_weekly(start, end)
