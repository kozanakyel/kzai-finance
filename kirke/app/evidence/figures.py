"""Hold every figure in a text to the evidence it cites.

A writer may round ("$134,602" as "$135k") but not invent: each number printed in digits must be a value of a
cited evidence row at the precision it is printed with. Dates, years, clock times and issue numbers are not figures.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December|"
          "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec")
_NOT_FIGURES = re.compile(
    rf"\[E\d+(?:\s*[,;]\s*E\d+)*\]|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}(?:st|nd|rd|th)?\s*(?:[–-]|to|and)\s*\d{{1,2}}\s+(?:{MONTHS})\b|"
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTHS})\b(?:\s+\d{{4}})?|\b(?:{MONTHS})\s+\d{{1,2}}\b(?:,?\s+\d{{4}})?|\b(?:19|20)\d{{2}}\b(?!\s*%)|"
    r"\b\d{1,2}:\d{2}\b|\b[Ii]ssue\s+\d+\b|\b\d{1,2}(?:st|nd|rd|th)\b|\b[A-Za-z]+-\d+\b|\bS&P 500\b")
_FIGURE = re.compile(r"(?<![\w.])(?P<sign>[-−+]?)\$?(?P<n>\d[\d,]*(?:\.\d+)?)\s?(?P<unit>%|percent\b|bn\b|billion\b|million\b|m\b|thousand\b|k\b|K\b|M\b)?")
_SCALE = {"bn": 1e9, "billion": 1e9, "million": 1e6, "m": 1e6, "M": 1e6, "thousand": 1e3, "k": 1e3, "K": 1e3}


def numbers_in(value: Any, limit: int = 20_000) -> set[float]:
    """Every number of an evidence payload, its rows counted too; numbers inside its texts as well."""
    found: set[float] = set()
    stack = [value]
    while stack and len(found) < limit:
        v = stack.pop()
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, (int, float)):
            found.add(abs(float(v)))
        elif isinstance(v, str):
            found.update(float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", v) if x.strip(","))
        elif isinstance(v, dict):
            stack.extend(v.values())
        elif isinstance(v, (list, tuple)):
            found.add(float(len(v)))
            stack.extend(v)
    return found


def figures(text: str) -> list[tuple[str, float, int, str]]:
    """The figures of a text: as printed, value, decimals and unit."""
    clean = _NOT_FIGURES.sub(" ", text or "")
    out = []
    for m in _FIGURE.finditer(clean):
        digits = m.group("n").rstrip(",")
        out.append((m.group(0).strip(), float(digits.replace(",", "")), len(digits.partition(".")[2]), m.group("unit") or ""))
    return out


def _held(value: float, decimals: int, unit: str, known: Iterable[float]) -> bool:
    slack = 0.5 * 10 ** -decimals + 1e-9
    scales = [1.0]
    if unit in _SCALE:
        scales = [_SCALE[unit], _SCALE[unit] / 1e6, 1.0]        # stored in dollars, in millions, or already in the unit
    elif unit in ("%", "percent"):
        scales = [1.0, 0.01]                                    # stored as 62.1 or as 0.621
    return any(abs(x / s - value) <= slack for x in known for s in scales)


def unheld(text: str, payloads: Iterable[Any]) -> list[str]:
    """The figures of ``text`` that no payload holds, as printed."""
    wanted = figures(text)
    if not wanted:
        return []
    known: set[float] = set()
    for payload in payloads:
        known |= numbers_in(payload)
    return list(dict.fromkeys(shown for shown, value, decimals, unit in wanted if not _held(value, decimals, unit, known)))
