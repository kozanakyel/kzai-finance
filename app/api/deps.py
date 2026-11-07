"""Dependencies of the read-only API: the shared store, the bearer key, a TTL cache.

Everything is async and loop-safe: one ``DataStore`` on the pooled engine lives
in ``app.state`` for the process, handlers ``await`` it, and the cache is a plain
dict guarded by nothing more than the single event loop (no threads touch it).
"""
from __future__ import annotations

import secrets
import time
from typing import Any, Awaitable, Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.settings import settings

_bearer = HTTPBearer(auto_error=False)


def get_store(request: Request):
    """The process-wide DataStore created in the lifespan (or injected by tests)."""
    store = getattr(request.app.state, "store", None)
    if store is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "store not ready")
    return store


async def require_key(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    """One read-only bearer key (``KZAI_API_KEY``). No key configured = the API is closed."""
    expected = settings.kzai_api_key
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "API key is not configured on the server")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "missing bearer token", headers={"WWW-Authenticate": "Bearer"}
        )
    if not secrets.compare_digest(credentials.credentials, expected):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "invalid token", headers={"WWW-Authenticate": "Bearer"}
        )


class TTLCache:
    """Tiny per-process cache: the record endpoint reads every persona row, and the
    stored data changes once a day, so a few minutes of memory beats a DB round-trip
    per request. Keys carry request values, so it holds at most ``max_items`` and the
    oldest goes first; ``clear()`` exists for tests."""

    def __init__(self, ttl_seconds: float, max_items: int = 256) -> None:
        self.ttl = ttl_seconds
        self.max_items = max_items
        self._items: dict[str, tuple[float, Any]] = {}

    async def get_or_compute(self, key: str, compute: Callable[[], Awaitable[Any]]) -> Any:
        now = time.monotonic()
        hit = self._items.get(key)
        if hit is not None and hit[0] > now:
            return hit[1]
        value = await compute()
        if self.ttl > 0:
            self._items.pop(key, None)  # a refreshed key becomes the newest
            self._items[key] = (now + self.ttl, value)
            while len(self._items) > self.max_items:
                del self._items[next(iter(self._items))]
        return value

    def clear(self) -> None:
        self._items.clear()


def get_cache(request: Request) -> TTLCache:
    return request.app.state.cache
