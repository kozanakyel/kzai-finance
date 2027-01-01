"""One UTC close per owner letter. Manual samples are separate from scheduled delivery."""
from __future__ import annotations

import json
import math
import re

from datetime import date, datetime, time, timedelta
from typing import Any

import yaml
from sqlalchemy import select, text

from app.config.settings import REPO_ROOT, settings
from app.documents.daily_mail import HISTORY_DAYS
from app.documents.night import Market, compose
from app.infra.db.models import Run
from app.infra.db.session import session
from app.infra.storage.base import new_secret
from app.kzai.client import kzai_get
from app.kzai.coins import coin_days
from app.kzai.days import load_days, sync_days
from app.workflows.owner_mail import mail_owner
from app.workflows.deterministic.daily_mail import editor, field_notes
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
    """The deployed jobs roster. Local checkouts read the same source without a build."""
    manifest = REPO_ROOT / "config/markets.json"
    if manifest.exists():
        coins = json.loads(manifest.read_text())
    else:
        config = yaml.safe_load((REPO_ROOT.parent / "kzai/deploy/docker-compose.yml").read_text())
        coins = json.loads(config["services"]["kzai-jobs"]["environment"]["CROWD_SYMBOLS"])
    if not isinstance(coins, list) or not coins or not all(re.fullmatch("[A-Z0-9]+", s) for s in coins):
        raise ValueError("Invalid scheduled markets")
    return list(dict.fromkeys(coins))


async def _market(day: date, symbol: str) -> Market:
    try:
        raw, why = await fetch_day(day, symbol)
        if not raw:
            reason = "No close recorded" if "404" in (why or "") else "Could not read close"
            return symbol, None, [], reason
        run = raw["run"]
        counts = [run[k] for k in ("heads_buy", "heads_sell", "heads_hold")]
        if (run["symbol"] != symbol or run["simulation_date"] != str(day) or run["mode"] != "live"
                or run["verdict"] not in ("bullish", "bearish", "neutral")
                or not math.isfinite(run["flow_ratio"]) or not math.isfinite(run["verdict_margin"])
                or not all(type(n) is int and n >= 0 for n in counts)
                or not sum(counts) or sum(counts) != len(raw["people"])):
            raise ValueError("Invalid close")
        try:
            strip = await history(symbol, day)
        except Exception:
            logger.warning("No history for %s", symbol)
            strip = []
        market = (symbol, raw, strip, None)
        # A malformed optional field must not prevent delivery of other markets.
        compose(day, [market])
        return market
    except Exception as exc:
        logger.warning("Unreadable close %s %s (%s)", day, symbol, type(exc).__name__)
        return symbol, None, [], "Could not verify close"


async def _letter(day: date, markets: list[Market]) -> tuple[dict[str, str], str]:
    opening, source = await editor.write(day, markets)
    return compose(day, markets, opening=(opening.title, opening.note) if opening else None), source


async def send_daily_mail(day: date, symbol: str | None = None, *, dry_run: bool = False) -> dict[str, Any]:
    """Explicit CLI request, independent of the automatic outbox."""
    markets = [await _market(day, s) for s in ([symbol] if symbol else symbols())]
    mail, source = (compose(day, markets), "template") if dry_run else await _letter(day, markets)
    status = "composed, not sent"
    if not dry_run:
        mail["subject"] = "Sample · " + mail["subject"]
        mail["key"] = f"kirke-sample-{day}-{symbol or 'all'}"
        status = "sent" if await mail_owner(mail, tag="daily-sample") else "not sent"
    return {"source": source, "day": day, "symbol": symbol or "all", "status": status, "subject": mail["subject"], "mail": mail}


async def run_if_due(now: datetime | None = None) -> list[dict[str, Any]] | None:
    """Freeze the first due payload before contacting Resend so retries use the same body and key."""
    now = now or utcnow()
    if not settings.daily_mail_auto or now.time() < _clock(settings.daily_mail_from_utc):
        return None
    day = closed_day(now)
    async with session() as db:
        if not await db.scalar(text("SELECT pg_try_advisory_xact_lock(144, :d)"), {"d": day.toordinal()}):
            return None
        rows = (await db.scalars(select(Run).where(Run.kind == "daily", Run.window_end == day))).all()
        if any(r.status in ("sent", "missing") for r in rows):
            return None  # includes legacy single-coin sends on the switchover day
        pending = next((r for r in rows if r.status == "pending"), None)
        if pending is None:
            coins = symbols()
            markets = [await _market(day, s) for s in coins]
            missing = [s for s, raw, _, _ in markets if raw is None]
            if missing and now.time() < _clock(settings.daily_mail_missing_utc):
                return None
            opening, source, pages = await field_notes.edition(day, markets)
            mail = compose(day, markets, opening=(opening.title, opening.note) if opening else None)
            for symbol, raw, _, _ in markets:
                if raw and symbol.removesuffix("USDT") in pages:
                    pages[symbol.removesuffix("USDT")].update(
                        run_id=raw["run"].get("run_id"), population=raw["run"].get("population_id"))
            mail["key"] = f"kirke-night-{day}"
            pending = Run(kind="daily", status="pending", window_start=day, window_end=day,
                          title=mail["subject"], secret=new_secret(), prompt_version=field_notes.VERSION,
                          output={"field_notes": pages, "note_source": source, "symbols": coins, "missing": missing, "mail": mail})
            db.add(pending)
            await db.flush()
        run_id = pending.id

    async with session() as db:
        row = await db.get(Run, run_id, with_for_update=True)
        if row.status != "pending":
            return None
        payload = dict(row.output)
        mail = payload.pop("mail")
        message_id = await mail_owner(mail, tag="daily-close")
        if message_id:
            row.status = "sent"
            row.finished_at = utcnow()
            row.output = dict(payload, message_id=message_id, kind="night")
        return [{"day": day, "symbol": "all", "status": row.status, "subject": row.title, "run_id": run_id}]
