"""Cut a request body into parts that repeat, and put it back together byte for byte.

A body is stored as an ordered list of SHA-256 hashes. Joining the parts in that order gives the
body back, whatever the cuts were: the cuts are places in the raw bytes, never a re-encoding.
So a cut in an odd place can only cost space; it can never change the text.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from itertools import pairwise

MIN_PART = 1024                       # a shorter string stays in the frame around it
LAYER = "\n\n---\n\n"                 # between the layers of a system prompt (app/people/stack.py)
# Blocks of the decide message (app/people/decide_prompt.py) that many people share on one night.
SHARED_BLOCKS = ("my_pages", "feed")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _strings(value) -> Iterator[str]:
    """Every string in a JSON value, in document order."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _encoded(text: str) -> tuple[bytes, ...]:
    """The two ways a client may write this string inside a JSON body, without its quotes."""
    return tuple(json.dumps(text, ensure_ascii=a)[1:-1].encode("utf-8") for a in (False, True))


def _cuts(body: bytes) -> list[int]:
    try:
        parsed = json.loads(body)
    except ValueError:
        return []
    cuts: set[int] = set()
    cursor = 0
    for text in _strings(parsed):
        if len(text) < MIN_PART:
            continue
        for raw in _encoded(text):
            start = body.find(raw, cursor)
            if start >= 0:
                break
        else:
            continue
        end = cursor = start + len(raw)
        cuts.update((start, end))
        layer = _encoded(LAYER)[0]
        at = body.find(layer, start, end)
        while at >= 0:
            cuts.add(at + len(layer))
            at = body.find(layer, at + len(layer), end)
        for name in SHARED_BLOCKS:
            at = body.find(_encoded(f', "{name}": ')[0], start, end)
            if at >= 0:
                cuts.add(at)
    return sorted(c for c in cuts if 0 < c < len(body))


def split(body: bytes) -> list[bytes]:
    edges = [0, *_cuts(body), len(body)]
    parts = [body[a:b] for a, b in pairwise(edges) if b > a]
    if b"".join(parts) != body:       # cannot happen; storing the body whole is always right
        return [body]
    return parts
