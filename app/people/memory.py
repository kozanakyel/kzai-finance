"""Memory, beliefs second. Pure.

A person's facts come from their own ledger rows (``app/people/experience.py``). A belief written on a reflection is kept only if it names one of
those facts verbatim; ``beliefs_grounded`` is that filter. Beliefs are words: they
enter the prompt stack and never the ledger.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from app.people.models import PersonaDayRecord, PersonMemory

# The window the owner chose on 2026-11-08. Nothing outside it is deleted: older days open
# through the notebook tool, and every month stays in the prompt.
RAW_JOURNAL_DAYS = 14
PROMPT_WEEKS = 8


def recent_journal(days: Iterable[PersonaDayRecord], today: date, n_days: int = RAW_JOURNAL_DAYS) -> list[str]:
    """My own journal lines of the last ``n_days`` days before today, dated, oldest first."""
    since = today - timedelta(days=n_days)
    return [f"{d.simulation_date.isoformat()}: {d.decision.journal}"
            for d in sorted(days, key=lambda d: d.simulation_date)
            if since <= d.simulation_date < today and d.decision.journal]


def memory_layers(memories: Iterable[PersonMemory], n_weeks: int = PROMPT_WEEKS) -> tuple[list[str], list[str]]:
    """``(weeks, months)`` for the prompt: the last ``n_weeks`` week notes and every month note,
    oldest first, each headed by the stretch it covers."""
    mine = sorted(memories, key=lambda m: (m.period_end, m.created_at))
    weeks = [f"Week {m.period_start.isoformat()} to {m.period_end.isoformat()}: {m.text}"
             for m in mine if m.kind == "week"][-n_weeks:]
    months = [f"{m.period_start.strftime('%B %Y')}: {m.text}" for m in mine if m.kind == "month"]
    return weeks, months


def week_memory(code: str, sunday: date, lines: list[str], note: str | None) -> PersonMemory | None:
    """The Sunday reflection kept as that week's memory, in the person's own words."""
    text = "\n".join(line.strip() for line in lines if line and line.strip())
    if note and note.strip():
        text = (text + "\n" + note.strip()).strip()
    if not text:
        return None
    return PersonMemory(persona_code=code, kind="week", period_start=sunday - timedelta(days=6), period_end=sunday, text=text)


def _norm(text: str) -> str:
    return " ".join(text.split()).strip().lower()


def beliefs_grounded(drafts: Iterable[tuple[str, str]], facts: Iterable[str]) -> list[tuple[str, str]]:
    """Keep ``(belief, from_fact)`` pairs whose fact is one of ``facts`` (whitespace and case
    forgiven, a fact quoted in part accepted); a belief with no fact behind it is dropped."""
    known = [_norm(f) for f in facts if f and f.strip()]
    kept: list[tuple[str, str]] = []
    for belief, fact in drafts:
        b, f = (belief or "").strip(), _norm(fact or "")
        if not b or not f:
            continue
        if any(f == k or (len(f) >= 12 and (f in k or k in f)) for k in known):
            kept.append((b, fact.strip()))
    return kept


__all__ = ["PROMPT_WEEKS", "RAW_JOURNAL_DAYS", "beliefs_grounded", "memory_layers", "recent_journal", "week_memory"]
