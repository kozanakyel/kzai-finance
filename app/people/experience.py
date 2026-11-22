"""My own history as facts. Pure arithmetic over a person's ledger rows.

``my_experience`` is what a person is told about their own trading before they decide
and before they reflect: counts, outcomes a week later, realized P&L, the deepest
drawdown, which standing orders fired, how often they did not look. Every number is
read from stored ``persona_days`` rows — nothing is estimated, nothing is invented, and
a person with no history gets no facts (``[]``, rendered ``null``), never a placeholder.

A belief (the weekly ``reflect`` task) must be written from one of these facts verbatim;
``app/people/memory.py::beliefs_grounded`` is the filter both the service and the tests use.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable

from app.finance.models import OrderSide
from app.people.models import PersonaDayRecord
from app.people.outlook import outlook_fact

EXPERIENCE_HORIZON_DAYS = 7


def _later_price(days: list[PersonaDayRecord], after: date) -> float | None:
    """The first stored close on or after ``after`` (``order.price`` is the day's close)."""
    for d in days:
        if d.simulation_date >= after:
            return d.order.price
    return None


def experience_facts(
    days: Iterable[PersonaDayRecord],
    today: date,
    window_days: int | None = None,
    horizon_days: int = EXPERIENCE_HORIZON_DAYS,
) -> list[str]:
    """Facts about my whole history (or the last ``window_days`` days when given), in first
    person, every number from the ledger."""
    from datetime import timedelta

    history = sorted((d for d in days if d.simulation_date < today), key=lambda d: d.simulation_date)
    recent = history if window_days is None else [d for d in history if (today - d.simulation_date).days <= window_days]
    if not recent:
        return []
    facts: list[str] = []
    buys = [d for d in recent if d.order.side == OrderSide.BUY]
    sells = [d for d in recent if d.order.side == OrderSide.SELL]
    quiet = len(recent) - len(buys) - len(sells)
    facts.append(
        (f"In the last {window_days} days" if window_days is not None else f"In my {len(recent)} days here")
        + f" I traded {len(buys) + len(sells)} times "
        f"({len(buys)} buys, {len(sells)} sells) and sat still {quiet} days."
    )

    checked_buys = [(d, _later_price(history, d.simulation_date + timedelta(days=horizon_days))) for d in buys]
    checked_buys = [(d, p) for d, p in checked_buys if p is not None]
    if checked_buys:
        up = sum(1 for d, p in checked_buys if p > d.order.price)
        facts.append(f"{up} of my {len(checked_buys)} buys were above my entry {horizon_days} days later.")
    checked_sells = [(d, _later_price(history, d.simulation_date + timedelta(days=horizon_days))) for d in sells]
    checked_sells = [(d, p) for d, p in checked_sells if p is not None]
    if checked_sells:
        down = sum(1 for d, p in checked_sells if p < d.order.price)
        facts.append(f"{down} of my {len(checked_sells)} sells were below my sale price {horizon_days} days later.")

    last = recent[-1].state_after
    deepest = min(d.state_after.drawdown_pct for d in recent)
    facts.append(f"My realized P&L is {last.realized_pnl_usd:.0f} USD; my deepest drawdown so far was {deepest:.1f}%.")
    if last.deposits_total_usd > 0:
        facts.append(f"{last.deposits_total_usd:.0f} USD of my equity arrived as deposits, not as gains.")

    fired = [d for d in recent if d.decision.order_source in ("reflex", "schedule")]
    if fired:
        names = sorted({d.decision.trigger for d in fired})
        facts.append(f"My standing orders fired {len(fired)} times ({', '.join(names)}) without asking me.")
    slept = sum(1 for d in recent if d.decision.asleep)
    if slept:
        facts.append(f"I did not look at the market on {slept} of those days.")
    calls = outlook_fact(history, today)
    if calls:
        facts.append(calls)
    return facts


__all__ = ["EXPERIENCE_HORIZON_DAYS", "experience_facts"]
