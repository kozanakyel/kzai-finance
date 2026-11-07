"""Text helpers shared by the newspaper and the person's search tool."""
from __future__ import annotations


_MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december"}


SPLIT_CHUNK_WORDS = 6


def split_long_query(query: str, n: int = 3, chunk_words: int = SPLIT_CHUNK_WORDS) -> list[str]:
    """Deterministic short queries from a long one: date words dropped, then cut into
    ``chunk_words``-word pieces, at most ``n``. Used when the model gave no short queries.
    TinyFish finds nothing for a 25-word keyword list (2026-10-18 trial)."""
    words = [w for w in (query or "").split()
             if w.lower().strip(",.") not in _MONTHS and not w.strip(",.").isdigit()]
    chunks = [" ".join(words[i:i + chunk_words]) for i in range(0, len(words), chunk_words)]
    return [c for c in chunks if c][:n]
