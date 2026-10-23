"""Memory, beliefs second (plan 019 stage 6). Pure.

A person's facts come from an arena's own rows (for BTC, ``core/btc/experience.py``
over the ledger). A belief written on a reflection is kept only if it names one of
those facts verbatim; ``beliefs_grounded`` is that filter. Beliefs are words: they
enter the prompt stack and never the ledger.
"""
from __future__ import annotations

from typing import Iterable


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
            kept.append((b[:280], fact.strip()))
    return kept


__all__ = ["beliefs_grounded"]
