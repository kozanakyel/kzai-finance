"""Did they open the paper today? One Jev draw per person with a written life, before the close.

A real person does not read the paper every day; some days they do not even look at the
headlines. For everyone who looks at the market at the close and has a written life, Jev
(TypeSafe's decision model) reads their day: who they are, their day plan, what they read and
watch, their habits, what the price did, their wallet, yesterday's close and their wake-ups so
far. It gives the probability that they opened the paper at all today; ``draw`` picks with a
seed per population, person and day, so a replayed day opens the same papers.

Whoever did not open it gets no ``my_pages`` (front page included); the ``read_section`` tool
stays offered, so they can still open a section themselves. A Jev failure counts as opened.
Words only: nothing here moves money.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.finance.models import WalletState
from app.infra.llm.jev import decide
from app.infra.services.tracing import traceable
from app.people.life import LifeFacts
from app.shared.logger import get_logger
from app.society.wakes import draw, seed_key

logger = get_logger("app.crowd.paper")

OPENED = ("yes", "no")
PAPER_LABEL = "close"

PAPER_INSTRUCTIONS = (
    "You judge one day in the life of a real retail investor in a small crowd that trades one coin. "
    "A daily newspaper about the markets and their coin comes out every day. Read who they are, how their "
    "day went, what they usually read and what happened to their money, and say whether this person most "
    "likely opened that paper at all today, even just to glance at the headlines."
)


class PaperQuestion(BaseModel):
    """Whether this person opened today's paper."""

    opened: Literal[OPENED] = Field(description="Did they open today's newspaper at all, even for the headlines?")


@dataclass(frozen=True)
class PaperDraw:
    """One person's answer: whether they opened the paper, the probability Jev gave for "yes"
    (None when Jev failed) and what the call cost."""

    opened: bool
    p_opened: float | None
    cost_usd: float


async def jev_paper(state: str) -> tuple[dict, float]:
    """Jev's probabilities for one person's day. Module-level so hermetic tests replace it."""
    _, probabilities, cost = await decide(PaperQuestion, PAPER_INSTRUCTIONS, state)
    return probabilities, cost


def paper_state(
    life: LifeFacts,
    day: date,
    market: dict,
    wallet: WalletState,
    yesterday: dict | None,
    day_so_far: list[dict] | None,
) -> str:
    """The person's day as plain text for the decision model."""
    lines = [
        f"{life.age}, {life.job}, living in {life.place}. Household: {life.household}.",
        f"Today is {day.strftime('%A')}, {day.isoformat()}.",
        "Their usual day: " + " | ".join(
            f"{s.start}-{s.end} {s.what}" + (" (checks the market)" if s.checks_market else "") for s in life.day_plan),
        "What they read and watch: " + " | ".join(f"{m.source} ({m.kind}, {m.how_often})" for m in life.media_diet),
    ]
    if life.habits:
        lines.append("Habits: " + " | ".join(life.habits))
    if market.get("price_change_24h_pct") is not None:
        lines.append(f"Today the price moved {market['price_change_24h_pct']:+.2f}% (close {market.get('close')}).")
    held = f"{wallet.units:g} coins" if wallet.units > 0 else "no coins"
    pnl = f", {wallet.unrealized_pnl_pct:+.2f}% unrealized" if wallet.unrealized_pnl_pct is not None else ""
    lines.append(f"Their wallet: ${wallet.cash_usd:,.2f} in cash and {held}{pnl}; "
                 f"{wallet.losing_streak} losing trades in a row; {wallet.days_since_trade} quiet days since the last trade.")
    if yesterday:
        lines.append(f"At yesterday's close they did {yesterday.get('action')} and wrote: {yesterday.get('journal') or '(nothing)'}")
    if day_so_far:
        lines.append("Earlier today: " + " | ".join(
            f"at {w.get('time')} ({w.get('doing')}) they looked, felt {w.get('mood')}, did {w.get('did')}"
            + (f", noted: {w['note']}" if w.get("note") else "") for w in day_so_far))
    return "\n".join(lines)


@traceable(run_type="chain", name="paper_draws", process_inputs=lambda i: {"day": str(i.get("day")), "people": len(i.get("states") or {})},
           process_outputs=lambda out: {code: d.opened for code, d in out.items()})
async def draw_papers(namespace: str, day: date, states: dict[str, str]) -> dict[str, PaperDraw]:
    """Ask Jev for everyone at once and draw. ``states`` is code -> ``paper_state`` text."""

    async def one(code: str, state: str) -> tuple[str, PaperDraw]:
        try:
            probabilities, cost = await jev_paper(state)
        except Exception as exc:  # noqa: BLE001 - a model that cannot answer leaves the paper open
            logger.warning({"message": "paper_jev_failed", "persona": code, "error": str(exc)[:200]})
            return code, PaperDraw(opened=True, p_opened=None, cost_usd=0.0)
        dist = probabilities.get("opened", {}) or {}
        total = sum(max(0.0, float(dist.get(o, 0.0) or 0.0)) for o in OPENED)
        if total <= 0:   # no distribution is no answer: the paper stays open, as on a failure
            logger.warning({"message": "paper_jev_no_probabilities", "persona": code})
            return code, PaperDraw(opened=True, p_opened=None, cost_usd=round(cost, 6))
        picked = draw(dist, OPENED, seed_key(namespace, code, day, PAPER_LABEL, "paper"))
        p_yes = round(max(0.0, float(dist.get("yes", 0.0) or 0.0)) / total, 6)
        return code, PaperDraw(opened=picked == "yes", p_opened=p_yes, cost_usd=round(cost, 6))

    return dict(await asyncio.gather(*(one(code, state) for code, state in states.items())))


__all__ = ["OPENED", "PaperDraw", "PaperQuestion", "draw_papers", "jev_paper", "paper_state"]
