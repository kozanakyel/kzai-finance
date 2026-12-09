"""The night mail: one short mail to the owner per closed KZAI day, computed in code (no model).

KZAI's night run starts at 00:17 UTC (a retry at 01:17) for the UTC day that just closed. From
``daily_mail_from_utc`` every worker round looks once whether that day is in KZAI's API:

    the day is there                                 -> the summary mail, once
    not there, before ``daily_mail_missing_utc``     -> nothing yet
    not there at or after it                         -> one mail saying there is no result
    there later the same UTC day                     -> the summary still goes out, once

What was sent is a ``runs`` row (kind ``daily``, the day as its window, status ``sent`` or
``missing``, the subject as its title), so a restart never mails twice. ``main.py daily-mail``
sends one by hand.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select

from app.config.settings import settings
from app.documents.daily_mail import compose_daily_mail
from app.infra.db.models import Run
from app.infra.db.session import session
from app.infra.storage.base import new_secret
from app.kzai.client import kzai_get
from app.kzai.days import load_days, sync_days
from app.workflows.owner_mail import mail_owner
from app.shared.clock import utcnow
from app.shared.errors import DeskError
from app.shared.logger import get_logger

logger = get_logger("runs.daily")


def closed_day(now: datetime) -> date:
    """The UTC day that closed before ``now``."""
    return now.date() - timedelta(days=1)


def _clock(hhmm: str) -> time:
    return time.fromisoformat(hhmm)


async def fetch_day(day: date) -> tuple[dict[str, Any] | None, str | None]:
    """The day as KZAI's API returns it, or None and what Kirke saw instead."""
    try:
        _, raw = await kzai_get("day", day)
        return raw, None
    except DeskError as exc:
        if "HTTP 404" in str(exc):
            return None, "KZAI's API has no run stored for this day (HTTP 404)."
        return None, f"KZAI's API could not be read: {exc}."


async def history() -> list[dict[str, Any]]:
    """Kirke's stored KZAI days, brought up to date first when the API answers."""
    try:
        await sync_days()
    except Exception as exc:  # noqa: BLE001 - the stored days still draw the strip
        logger.warning("kzai days not synced for the night mail: %s", exc)
    return await load_days()


async def _statuses(day: date) -> set[str]:
    async with session() as db:
        return set((await db.execute(select(Run.status).where(Run.kind == "daily", Run.window_end == day))).scalars())


async def _record(day: date, mail: dict[str, str], status: str, message_id: str) -> int:
    async with session() as db:
        row = Run(kind="daily", status=status, window_start=day, window_end=day, title=mail["subject"], secret=new_secret(),
                  prompt_version="none", finished_at=utcnow(), output={"message_id": message_id, "kind": mail["kind"]})
        db.add(row)
        await db.flush()
        return row.id


async def _send(day: date, raw: dict[str, Any] | None, reason: str | None, *, dry_run: bool = False) -> dict[str, Any]:
    """Compose the mail for ``day`` and, unless ``dry_run``, send it to the owner and record it."""
    mail = compose_daily_mail(day, raw, await history() if raw is not None else [], symbol=settings.symbol, reason=reason)
    status = "sent" if raw is not None else "missing"
    outcome: dict[str, Any] = {"day": day, "status": status, "subject": mail["subject"], "mail": mail}
    if dry_run:
        outcome["status"] = f"{mail['kind']} composed, not sent"
        return outcome
    message_id = await mail_owner(mail, tag=f"daily-{status}")
    if message_id is None:                    # no address, no key or a refused send: the next round tries again
        outcome["status"] = "not sent"
        return outcome
    outcome["run_id"] = await _record(day, mail, status, message_id)
    return outcome


async def send_daily_mail(day: date, *, dry_run: bool = False) -> dict[str, Any]:
    """The night mail for ``day`` now, by hand: sent (and recorded) even when one went out already."""
    raw, why = await fetch_day(day)
    return await _send(day, raw, why, dry_run=dry_run)


async def run_if_due(now: datetime | None = None) -> dict[str, Any] | None:
    """One worker round: the mail for the day that just closed, when it is due and not sent yet."""
    now = now or utcnow()
    if not settings.daily_mail_auto or now.time() < _clock(settings.daily_mail_from_utc):
        return None
    day = closed_day(now)
    done = await _statuses(day)
    if "sent" in done:
        return None
    raw, why = await fetch_day(day)
    if raw is None:
        if "missing" in done or now.time() < _clock(settings.daily_mail_missing_utc):
            return None
        why = (f"{why} Kirke looked at {now:%H:%M} UTC; if the day appears before the end of the UTC day, "
               "the summary still comes.")
    return await _send(day, raw, why)
