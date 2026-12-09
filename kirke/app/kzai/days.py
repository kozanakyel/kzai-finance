"""The local copy of KZAI's days (``kzai_days``).

A stored day never changes, so a day is fetched once, in full, and kept. Every missing day is
fetched at the same time. The calendar is the one-line-per-day table the main agent plans from.
A run reads its days once (``days_of``) and keeps them on ``state.days``.
"""
from __future__ import annotations

import asyncio
from datetime import date
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.infra.db.models import KzaiDay
from app.infra.db.session import session
from app.kzai.client import kzai_get
from app.shared.errors import ExternalAPIError
from app.shared.logger import get_logger

if TYPE_CHECKING:
    from app.runtime.state import RunState

logger = get_logger("kzai.days")

_LOADING = asyncio.Lock()


async def _fetch_day(day: date) -> tuple[date, dict[str, Any] | None]:
    for attempt in range(4):
        try:
            _, raw = await kzai_get("day", day)
            return day, raw
        except ExternalAPIError as exc:
            if "429" not in str(exc) or attempt == 3:
                logger.warning("kzai day %s not fetched: %s", day, exc)
                return day, None
            await asyncio.sleep(2.0 * (attempt + 1))
    return day, None


async def sync_days() -> dict[str, Any]:
    """Bring ``kzai_days`` up to date with the API's record. Returns what the record says:
    first and last day, how many are stored, how many were fetched now."""
    url, record = await kzai_get("record")
    dates = [date.fromisoformat(d) for d in record["equity"]["dates"]]
    async with session() as db:
        have = set((await db.execute(select(KzaiDay.day))).scalars())
    missing = [d for d in dates if d not in have]
    fetched = await asyncio.gather(*[_fetch_day(d) for d in missing])
    rows = [{"day": d, "payload": raw} for d, raw in fetched if raw is not None]
    if rows:
        async with session() as db:
            await db.execute(insert(KzaiDay).values(rows).on_conflict_do_nothing(index_elements=["day"]))
    return {"record_url": url, "record": record, "first_day": dates[0] if dates else None,
            "last_day": dates[-1] if dates else None, "n_days": len(dates), "n_fetched": len(rows),
            "n_missing": len(missing) - len(rows)}


async def load_days(start: date | None = None, end: date | None = None) -> list[dict[str, Any]]:
    """Stored days, oldest first, each as the API returned it."""
    query = select(KzaiDay.payload).order_by(KzaiDay.day)
    if start:
        query = query.where(KzaiDay.day >= start)
    if end:
        query = query.where(KzaiDay.day <= end)
    async with session() as db:
        return list((await db.execute(query)).scalars())


async def days_of(state: "RunState") -> list[dict[str, Any]]:
    """The run's KZAI days, oldest first: synced with the API and loaded once per run. When the
    API cannot be reached, the days already stored still serve."""
    if state.days:
        return state.days
    async with _LOADING:
        if not state.days:
            try:
                await sync_days()
            except Exception as exc:  # noqa: BLE001 - the stored days are still good
                logger.warning("kzai days not synced: %s", exc)
            state.days = await load_days()
    return state.days


def day_row(raw: dict[str, Any]) -> dict[str, Any]:
    """One day as one line: the close, the move, what the crowd said and what it did."""
    run = raw["run"]
    market = raw.get("market") or {}
    belief = (run.get("payload") or {}).get("belief") or {}
    return {
        "date": run["simulation_date"], "mode": run.get("mode"), "close": run.get("close"),
        "change_24h_pct": market.get("price_change_24h_pct"), "change_7d_pct": market.get("price_change_7d_pct"),
        "rsi": market.get("rsi"), "verdict": run.get("verdict"),
        "read_bearish": belief.get("heads_bearish"), "read_bullish": belief.get("heads_bullish"),
        "buyers": run.get("heads_buy"), "sellers": run.get("heads_sell"), "holders": run.get("heads_hold"),
        "asleep": run.get("heads_asleep"), "n_people": run.get("n_personas"),
        "buy_usd": run.get("buy_usd"), "sell_usd": run.get("sell_usd"), "net_flow_usd": run.get("net_flow_usd"),
        "crowd_equity_usd": run.get("crowd_equity_usd"), "cash_share": (raw.get("rule_check") or {}).get("cash_share"),
    }


def calendar(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [day_row(raw) for raw in days]
