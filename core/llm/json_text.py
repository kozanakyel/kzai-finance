"""Read the JSON object out of a model's text answer.

OpenAI's JSON mode returns bare JSON. Claude has no JSON mode on the Messages API: it is
asked for JSON in the prompt and usually answers with it, but sometimes wraps it in a
```json fence or puts a sentence before or after it. ``parse_json_object`` accepts all
three shapes and returns the same dict ``json.loads`` would have returned for bare JSON,
so a service can move between providers without changing what it validates.

Control characters inside strings are accepted (``strict=False``): models write real line
breaks inside a long string value, which strict JSON forbids. Measured 2026-10-18: Haiku
5.5 did so on 10 of 30 newspaper-sentiment answers, every one otherwise valid.

Pure stdlib (core layer rule): no provider types, no I/O.
"""
from __future__ import annotations

import json
import re
from typing import Any

_FENCE = re.compile(r"```[ \t]*(?:json|JSON)?[ \t]*\r?\n?(.*?)```", re.S)


def parse_json_object(text: str | None) -> dict[str, Any]:
    """The JSON object a model answered with.

    Tried in order: the whole answer as JSON, then each fenced block, then the first
    ``{`` in the text from which a complete object decodes (prose before or after it,
    and braces inside that prose, are ignored). Raises ``ValueError`` when no object
    decodes, so callers keep their existing ``except`` paths; a JSON array or scalar
    answer is not an object and is refused the same way.
    """
    s = (text or "").strip()
    if not s:
        raise ValueError("empty model answer, no JSON object")

    for candidate in (s, *(m.group(1).strip() for m in _FENCE.finditer(s))):
        try:
            value = json.loads(candidate, strict=False)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value

    decoder = json.JSONDecoder(strict=False)
    start = s.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(s, start)
        except ValueError:
            value = None
        if isinstance(value, dict):
            return value
        start = s.find("{", start + 1)

    raise ValueError(f"no JSON object in model answer: {s[:120]!r}")
