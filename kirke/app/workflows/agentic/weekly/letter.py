"""The weekly issue as a letter: one behavioural finding, in the shape that finding asks for.

Code fills the record and scans the week; the letter's agent (app/agents/letter/run.py) does the rest; storing,
printing and the owner's mail are the same steps as for every run (app/workflows/agentic/common.py).
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlalchemy import select

from app.agents.letter.run import run_letter
from app.crowd.loading import load_record
from app.crowd.brief import context, reading
from app.crowd.record import schema
from app.crowd.signals import scan
from app.documents.store import read_index
from app.documents.types import Publication
from app.evidence.log import Datum
from app.infra.db.models import Run
from app.infra.db.session import session
from app.kzai.public import kzai_public_url
from app.runtime.state import RunState
from app.tools.letter import _query_datum
from app.workflows.agentic.common import execute, open_run

DAYS_SQL = ("SELECT coin, date, mode, close, change_24h_pct, verdict, read_bearish, read_bullish, buyers, sellers, "
            "ROUND(chosen_buy_usd) chosen_buy_usd, ROUND(chosen_sell_usd) chosen_sell_usd, ROUND(order_buy_usd) order_buy_usd, "
            "ROUND(order_sell_usd) order_sell_usd, cash_share FROM days WHERE week_start='{w}' ORDER BY coin, date")
MARKET_SQL = "SELECT * FROM market WHERE date >= DATE('{w}', '-7 days') ORDER BY date"


def _rows(datum: Datum) -> str:
    return "\n".join([" | ".join(datum.data["columns"]), *(" | ".join("" if v is None else str(v) for v in r.values()) for r in datum.data["rows"])])


async def _before(state: RunState, limit: int = 5) -> list[dict[str, Any]]:
    """The issues published before this week, newest first."""
    try:
        issues = await read_index(state.store)
    except Exception as exc:  # noqa: BLE001 - a letter can be written without them
        state.notes.append(f"earlier issues could not be read: {type(exc).__name__}: {exc}"[:200])
        return []
    return [i for i in issues if str(i.get("window_end")) < str(state.window_start)][:limit]


async def _earlier_letters(before: date, limit: int = 4) -> list[dict[str, Any]]:
    """What the letters before this week were about, newest first: behaviour, mechanism, shape and finding."""
    async with session() as db:
        rows = (await db.scalars(select(Run).where(Run.kind == "weekly", Run.status.in_(("published", "draft")), Run.window_end < before)
                                 .order_by(Run.window_end.desc(), Run.id.desc()).limit(limit * 3))).all()
    weeks: dict[date, dict[str, Any]] = {}
    for row in rows:                            # a week drafted twice counts once, by its latest draft
        said = (row.output or {}).get("assessment") or {}
        if said.get("shape"):
            weeks.setdefault(row.window_end, {"week_end": str(row.window_end), **{k: said.get(k) for k in ("behaviour", "mechanism", "shape", "finding")}})
    return list(weeks.values())[:limit]


async def letter_task(state: RunState, watch: list[str]) -> str:
    """The brief: the scan, the week's days and market as filed evidence, the earlier issues and the tables."""
    week = str(state.window_start)
    scanned = await state.log.add(Datum("KZAI's stored days, scanned by Kirke", kzai_public_url("record"), scan(state.record, week), kind="kzai.scan"))
    days = await state.log.add(_query_datum(state, DAYS_SQL.format(w=week), "the week's days, every coin"))
    market = await state.log.add(_query_datum(state, MARKET_SQL.format(w=week), "the real market this week and the week before"))
    story, read = state.story, reading(state)
    press = []
    if story and read:
        read = await state.log.add(read)
        led = story.data["level"] == "dominant"
        press = [f"## The week's press: {story.data['level']}\n"
                 + ("One story led the headlines. The letter is about it: name it in the title and the dek, and tell how the crowd read it."
                    if led else "No story led the headlines. The week may be routine; say what the crowd did with it.")
                 + f"\nWhat the press wrote about beside what the crowd gave as its reasons [{read.key}] (words, not subjects: 'ai' or 'fears' also stand "
                   f"in other stories, so count the subject with its own words in the table reasons)\n{_rows(read)}"]
    parts = [f"Write the letter for the week {state.window_start} to {state.window_end} (Sunday to Saturday, UTC). The record ends on "
             f"{state.window_end}: nothing later is known.",
             *press, context(state),
             f"## The scan [{scanned.key}]\n{json.dumps(scanned.data, ensure_ascii=False)}",
             f"## The week's days [{days.key}]\n{_rows(days)}", f"## The market, this week and the one before [{market.key}]\n{_rows(market)}"]
    earlier = await _before(state)
    if earlier:
        parts.append("## What earlier issues said (do not repeat a finding or a picture)\n" + "\n".join(
            f"- Issue {i.get('number')} ({i.get('window_start')} to {i.get('window_end')}): {i.get('title')}. {i.get('dek')}" for i in earlier))
    if state.earlier_letters:
        parts.append("## The last letters, newest first (prefer a fresh question and visual approach, never suppress a recurring event)\n"
                     + json.dumps(state.earlier_letters, ensure_ascii=False))
    if watch:
        parts.append("## The conditions the last issue left for this week\n" + "\n".join(f"- {w}" for w in watch))
    if state.instructions:
        parts.append(f"## The owner's words for this issue\n{state.instructions}")
    parts.append(f"## The record's tables (SQLite; BTC rows unless you ask for ETH or STRK)\n{schema()}")
    return "\n\n".join(parts)


async def run_weekly_letter(start: date, end: date, *, instructions: str | None = None, store=None) -> dict[str, Any]:
    from app.workflows.agentic.weekly.flow import previous_watch

    state = await open_run("weekly", window_start=start, window_end=end, instructions=instructions, store=store)
    state.days = [d for d in state.days if d["run"]["simulation_date"] <= str(end)]
    state.tier = "weekly_issue"

    async def write(run: RunState, task: str) -> tuple[Any, Publication]:
        run.record = await load_record(run)
        run.earlier_letters = await _earlier_letters(start)
        _, watch = await previous_watch(start)
        return await run_letter(run, await letter_task(run, watch))

    return await execute(state, f"Weekly letter, {start} to {end}", write=write)
