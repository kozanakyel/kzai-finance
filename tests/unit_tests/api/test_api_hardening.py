"""The API keeps its schema pages closed and its memory cache bounded. Free: no DB, no network."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app.api.deps import TTLCache
from app.api.main import create_app
from app.config import settings as settings_module

SCHEMA_PAGES = ("/docs", "/redoc", "/openapi.json")


async def _no_store():
    return object()


def _value(v):
    async def compute():
        return v

    return compute


def test_schema_pages_are_closed_by_default(monkeypatch):
    monkeypatch.setattr(settings_module.settings, "api_docs_enabled", False)
    with TestClient(create_app(store_factory=_no_store)) as client:
        for path in SCHEMA_PAGES:
            assert client.get(path).status_code == 404, path
        assert client.get("/health").status_code == 200


def test_schema_pages_open_only_when_asked(monkeypatch):
    monkeypatch.setattr(settings_module.settings, "api_docs_enabled", True)
    with TestClient(create_app(store_factory=_no_store)) as client:
        for path in SCHEMA_PAGES:
            assert client.get(path).status_code == 200, path


@pytest.mark.asyncio
async def test_cache_never_holds_more_than_its_limit():
    cache = TTLCache(ttl_seconds=300, max_items=3)
    for i in range(10):
        await cache.get_or_compute(f"k{i}", _value(i))
    assert list(cache._items) == ["k7", "k8", "k9"]


@pytest.mark.asyncio
async def test_cache_still_serves_what_it_holds():
    cache = TTLCache(ttl_seconds=300, max_items=3)
    assert await cache.get_or_compute("a", _value(1)) == 1
    assert await cache.get_or_compute("a", _value(2)) == 1


@pytest.mark.asyncio
async def test_a_refreshed_key_is_the_last_to_go():
    cache = TTLCache(ttl_seconds=0.0001, max_items=2)
    await cache.get_or_compute("old", _value(1))
    await cache.get_or_compute("other", _value(2))
    # Both have expired by now: computing "old" again makes it the newest.
    while cache._items["old"][0] > time.monotonic():
        pass
    await cache.get_or_compute("old", _value(3))
    await cache.get_or_compute("new", _value(4))
    assert list(cache._items) == ["old", "new"]
    assert cache._items["old"][1] == 3
