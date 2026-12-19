"""Small text helpers shared across the app."""
from __future__ import annotations

from typing import Any


def no_nul(value: Any) -> Any:
    """The value with NUL characters removed, at any depth: Postgres refuses them in text and JSONB."""
    if isinstance(value, str):
        return value.replace("\x00", "") if "\x00" in value else value
    if isinstance(value, dict):
        return {no_nul(k): no_nul(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [no_nul(v) for v in value]
    return value
