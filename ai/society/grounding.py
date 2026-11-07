"""Grounding for words a person writes (plan 019 stages 3, 5, 6). Pure, topic-free.

A person may only cite numbers that are in the input they were given; a post, a DM,
a group message or a belief carrying any other number is dropped. This is the society
layer's check — it knows nothing about markets. An arena's decision validator (for
BTC, ``ai/crowd/validator.py``) adds its own checks on top: quotes against the pages,
values against named fields, sizes from the person's table.
"""
from __future__ import annotations

import json
import math
import re
from typing import Any

from core.llm.json_text import parse_json_object

MAX_TEXT = 280
# A number is bounded by non-word characters: "24h" and "$950m" are units, not numbers.
NUMBER = re.compile(r"(?<![\w.])[-+]?\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w.])|(?<![\w.])[-+]?\$?\d+(?:\.\d+)?(?![\w.])")


def extract_json_object(text: str) -> str:
    """The JSON object in a text answer (for non-JSON-mode models), as a JSON string.

    Delegates to ``core.llm.json_text.parse_json_object`` (bare, fenced, or prose around
    it). When nothing decodes the text comes back unchanged, so the caller's
    ``json.loads`` raises exactly as before.
    """
    try:
        return json.dumps(parse_json_object(text), ensure_ascii=False, separators=(",", ":"))
    except ValueError:
        return text or ""


def leaf_numbers(value: Any, out: list[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        if math.isfinite(float(value)):
            out.append(float(value))
    elif isinstance(value, dict):
        for v in value.values():
            leaf_numbers(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            leaf_numbers(v, out)
    elif isinstance(value, str):
        for m in NUMBER.findall(value):
            try:
                out.append(float(m.replace("$", "").replace(",", "")))
            except ValueError:
                pass


def input_numbers(payload: dict) -> list[float]:
    """Every number in the input, as floats, including the ones written inside the pages."""
    out: list[float] = []
    leaf_numbers(payload, out)
    return out


def number_in_input(value: float, numbers: list[float]) -> bool:
    """A cited number is in the input if some input number equals it after rounding
    either side to the precision the person used (so 61.2 matches 61.23, 4000 matches
    4000.0, 4.7 matches 4.74) — never if it is merely close."""
    for n in numbers:
        for candidate in (n, -n):          # "down 2.4%" cites -2.4; the sign lives in the words
            if candidate == value:
                return True
            for digits in (0, 1, 2):
                if round(candidate, digits) == round(value, digits) and abs(candidate - value) <= 0.5 * 10 ** -digits + 1e-9:
                    return True
    return False


def ground_text(text: str | None, numbers: list[float], label: str, notes: list[str]) -> str | None:
    if not text:
        return None
    text = str(text).strip()
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT].rstrip()
        notes.append(f"{label} clipped to {MAX_TEXT} characters")
    for m in NUMBER.findall(text):
        try:
            cited = float(m.replace("$", "").replace(",", ""))
        except ValueError:
            continue
        if not number_in_input(cited, numbers):
            notes.append(f"{label} dropped: number {m} is not in the input")
            return None
    return text


__all__ = ["MAX_TEXT", "NUMBER", "extract_json_object", "ground_text", "input_numbers", "leaf_numbers", "number_in_input"]
