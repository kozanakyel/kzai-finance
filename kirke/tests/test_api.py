"""kirke-api against the real Postgres: liveness, the bearer key, capacity, and the closed intake."""
from __future__ import annotations

import httpx
import pytest

from desk.api.main import app
from desk.config.settings import settings
from desk.shared.clock import today

QUESTION = {"question": "BTC fell 10% in a week. Did the crowd panic?", "email": "reader@example.test", "lang": "en",
            "consent": True}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(settings, "kirke_api_key", "test-key")
    monkeypatch.setattr(settings, "intake_open", False)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://kirke-api")


async def test_health_is_open_and_says_intake_is_closed(api, monkeypatch):
    monkeypatch.setenv("GIT_SHA", "0123456789abcdef0123")
    answer = await api.get("/health")
    assert answer.json()["version"] == "0123456789ab"
    assert answer.status_code == 200 and answer.json()["status"] == "ok" and answer.json()["intake_open"] is False


async def test_everything_else_needs_the_key(api, monkeypatch):
    assert (await api.get("/capacity")).status_code == 401
    assert (await api.get("/capacity", headers={"Authorization": "Bearer wrong"})).status_code == 401
    monkeypatch.setattr(settings, "kirke_api_key", "")
    assert (await api.get("/capacity", headers={"Authorization": "Bearer test-key"})).status_code == 503


async def test_capacity_reads_the_queue(api):
    answer = await api.get("/capacity", headers={"Authorization": "Bearer test-key"})
    body = answer.json()
    assert answer.status_code == 200 and body["per_day"] == settings.reports_per_day
    assert 0 <= body["taken_today"] <= body["per_day"] and body["next_free_day"] >= str(today())


async def test_requests_are_not_taken_yet(api):
    answer = await api.post("/requests", json=QUESTION, headers={"Authorization": "Bearer test-key"})
    assert answer.status_code == 503 and answer.json()["detail"] == "coming_soon"
    bad = await api.post("/requests", json={**QUESTION, "lang": "de"}, headers={"Authorization": "Bearer test-key"})
    assert bad.status_code == 422
