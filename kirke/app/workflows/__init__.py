"""Kirke's workflows: each one a package with its steps in ``flow.py``.

    agentic/        a model takes part
      weekly/       the Sunday issue draft                     worker (Sunday), main.py weekly
      answer/       the answer to a question the owner picked  main.py answer N
      intake/       the guard reads new questions; acks        worker (every round)
      chat/         one turn of the owner's chat with Kirke    main.py chat, playground, POST /chat
    deterministic/  no model
      daily_mail/   the night mail per closed KZAI day & coin  worker (from 01:17 UTC), main.py daily-mail
      digest/       the owner's daily list of new questions    worker (once a day), main.py digest
      publish/      publish, send, discard a draft             main.py publish / send / discard
    app/studio/invites.py  Studio waitlist: owner mail, acks,  worker (every round)
                           Access list syncs, welcomes

``owner_mail.py`` mails the owner for all of them. The worker runs ``SCHEDULE`` in order every
round; each step has its own try, so one failing step never keeps the others from their turn.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any, Awaitable, Callable


@dataclass(frozen=True)
class Scheduled:
    """A workflow the worker looks at every round: ``run_if_due`` does its work when it is due and
    returns what it did (or nothing); ``report`` turns that into the worker's log line."""

    name: str
    target: str                                    # module:function, called with no arguments
    report: Callable[[Any], str | None]
    shows_outcome: bool = False                    # a run's outcome, printed whole by main.py

    def due(self) -> Awaitable[Any]:
        module, _, function = self.target.partition(":")
        return getattr(importlib.import_module(module), function)()


def _intake(done: dict[str, int]) -> str | None:
    if any(done.values()):
        return f"questions: {done['read']} read by the guard, {done['acknowledged']} acknowledged"
    return None


def _digest(listed: int) -> str | None:
    return f"questions: the owner was mailed a list of {listed}" if listed else None


def _studio(done: dict[str, int]) -> str | None:
    if any(done.values()):
        return (f"studio seats: {done['requests']} new requests mailed, {done['synced']} Access syncs, "
                f"{done['welcomed']} welcomes")
    return None


def _night(mailed: list[dict[str, Any]] | None) -> str | None:
    if not mailed:
        return None
    return "\n".join(f"night mail {m['day']} {m['symbol']}: {m['status']}: {m['subject']}" for m in mailed)


SCHEDULE: tuple[Scheduled, ...] = (
    Scheduled("intake", "app.workflows.agentic.intake.flow:run_if_due", _intake),
    Scheduled("digest", "app.workflows.deterministic.digest.flow:run_if_due", _digest),
    Scheduled("studio seats", "app.studio.invites:run_if_due", _studio),
    Scheduled("night mail", "app.workflows.deterministic.daily_mail.flow:run_if_due", _night),
    Scheduled("weekly", "app.workflows.agentic.weekly.flow:run_if_due", lambda outcome: None, shows_outcome=True),
)


async def run_round(say: Callable[..., None], show: Callable[[dict[str, Any]], None] | None = None) -> None:
    """One worker round: every scheduled workflow in order, each in its own try."""
    for step in SCHEDULE:
        try:
            outcome = await step.due()
        except Exception as exc:  # noqa: BLE001 - the next workflow still gets its turn
            say(f"{step.name} failed:", type(exc).__name__, exc)
            continue
        line = step.report(outcome)
        if line:
            say(line)
        if step.shows_outcome and outcome and show is not None:
            show(outcome)


__all__ = ["SCHEDULE", "Scheduled", "run_round"]
