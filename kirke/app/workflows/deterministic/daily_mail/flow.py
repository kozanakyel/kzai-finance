"""The night mail: one short mail to the owner per closed KZAI day and coin, computed in code (no model).

KZAI's night run starts at 00:17 UTC (a retry at 01:17) for the UTC day that just closed, every coin
of ``daily_mail_symbols`` one after another, Bitcoin first. From ``daily_mail_from_utc`` every
worker round looks once, coin by coin, whether that coin's day is in KZAI's API:

    the day is there                                 -> the summary mail, once
    not there, before ``daily_mail_missing_utc``     -> nothing yet
    not there at or after it                         -> one mail saying there is no result
    there later the same UTC day                     -> the summary still goes out, once

Each coin is its own mail, with its own "no result" mail; one coin failing never keeps the next
from its mail. What was sent is a ``runs`` row (kind ``daily``, the day as its window, status
``sent`` or ``missing``, the subject as its title, the coin as ``output.symbol``), so a restart
never mails twice. Rows from before the altcoins carry no ``output.symbol``: the subject
("KZAI BTCUSDT 2026-12-19 · ...") names their coin. ``main.py daily-mail`` sends one by hand.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select

from app.config.settings import settings
from app.documents.daily_mail import HISTORY_DAYS, compose_daily_mail
from app.infra.db.models import Run
from app.infra.db.session import session
from app.infra.storage.base import new_secret
from app.kzai.client import kzai_get
from app.kzai.coins import coin_days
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


async def fetch_day(day: date, symbol: str) -> tuple[dict[str, Any] | None, str | None]:
    """The coin's day as KZAI's API returns it, or None and what Kirke saw instead."""
    try:
        _, raw = await kzai_get("day", day, symbol=symbol)
        return raw, None
    except DeskError as exc:
        if "HTTP 404" in str(exc):
            return None, "KZAI's API has no run stored for this day (HTTP 404)."
        return None, f"KZAI's API could not be read: {exc}."


async def history(symbol: str, day: date) -> list[dict[str, Any]]:
    """The days for the strip of the last verdicts: Bitcoin's from Kirke's stored days, brought up to
    date first when the API answers; an altcoin's straight from the API (Kirke stores only Bitcoin's)."""
    if symbol != "BTCUSDT":
        try:
            return await coin_days(symbol, day - timedelta(days=HISTORY_DAYS), day)
        except Exception as exc:  # noqa: BLE001 - the mail still goes, with the day alone in its strip
            logger.warning("%s days not read for the night mail: %s", symbol, exc)
            return []
    try:
        await sync_days()
    except Exception as exc:  # noqa: BLE001 - the stored days still draw the strip
        logger.warning("kzai days not synced for the night mail: %s", exc)
    return await load_days()


def symbols() -> list[str]:
    """The coins that get a night mail, in mail order (Bitcoin first)."""
    return list(settings.daily_mail_symbols)


def _symbol_of(row: Run) -> str | None:
    """The coin a night-mail row was for: ``output.symbol``, or for an older row the subject's second word."""
    named = (row.output or {}).get("symbol")
    if named:
        return str(named)
    words = (row.title or "").split()
    return words[1] if len(words) > 1 and words[0] == "KZAI" else None


async def _statuses(day: date, symbol: str) -> set[str]:
    async with session() as db:
        rows = (await db.execute(select(Run).where(Run.kind == "daily", Run.window_end == day))).scalars().all()
    return {r.status for r in rows if _symbol_of(r) == symbol}


async def _record(day: date, symbol: str, mail: dict[str, str], status: str, message_id: str) -> int:
    async with session() as db:
        row = Run(kind="daily", status=status, window_start=day, window_end=day, title=mail["subject"], secret=new_secret(),
                  prompt_version="none", finished_at=utcnow(),
                  output={"message_id": message_id, "kind": mail["kind"], "symbol": symbol})
        db.add(row)
        await db.flush()
        return row.id


async def _send(day: date, symbol: str, raw: dict[str, Any] | None, reason: str | None, *,
                dry_run: bool = False) -> dict[str, Any]:
    """Compose the coin's mail for ``day`` and, unless ``dry_run``, send it to the owner and record it."""
    mail = compose_daily_mail(day, raw, await history(symbol, day) if raw is not None else [], symbol=symbol, reason=reason)
    status = "sent" if raw is not None else "missing"
    outcome: dict[str, Any] = {"day": day, "symbol": symbol, "status": status, "subject": mail["subject"], "mail": mail}
    if dry_run:
        outcome["status"] = f"{mail['kind']} composed, not sent"
        return outcome
    message_id = await mail_owner(mail, tag=f"daily-{status}-{symbol}")
    if message_id is None:                    # no address, no key or a refused send: the next round tries again
        outcome["status"] = "not sent"
        return outcome
    outcome["run_id"] = await _record(day, symbol, mail, status, message_id)
    return outcome


async def send_daily_mail(day: date, symbol: str = "BTCUSDT", *, dry_run: bool = False) -> dict[str, Any]:
    """The coin's night mail for ``day`` now, by hand: sent (and recorded) even when one went out already."""
    raw, why = await fetch_day(day, symbol)
    return await _send(day, symbol, raw, why, dry_run=dry_run)


async def _coin_if_due(now: datetime, day: date, symbol: str) -> dict[str, Any] | None:
    """The coin's mail for ``day``, when it is due and not sent yet."""
    done = await _statuses(day, symbol)
    if "sent" in done:
        return None
    raw, why = await fetch_day(day, symbol)
    if raw is None:
        if "missing" in done or now.time() < _clock(settings.daily_mail_missing_utc):
            return None
        why = (f"{why} Kirke looked at {now:%H:%M} UTC; if the day appears before the end of the UTC day, "
               "the summary still comes.")
    return await _send(day, symbol, raw, why)


async def run_if_due(now: datetime | None = None) -> list[dict[str, Any]] | None:
    """One worker round: each coin's mail for the day that just closed, when it is due and not sent
    yet, in mail order. What went out (or was tried), or None when nothing was due."""
    now = now or utcnow()
    if not settings.daily_mail_auto or now.time() < _clock(settings.daily_mail_from_utc):
        return None
    day = closed_day(now)
    outcomes: list[dict[str, Any]] = []
    for symbol in symbols():
        try:
            outcome = await _coin_if_due(now, day, symbol)
        except Exception as exc:  # noqa: BLE001 - one coin failing never keeps the next from its mail
            logger.warning("night mail %s %s failed: %s: %s", symbol, day, type(exc).__name__, exc)
            outcome = {"day": day, "symbol": symbol, "status": f"failed ({type(exc).__name__})", "subject": str(exc)}
        if outcome is not None:
            outcomes.append(outcome)
    return outcomes or None
