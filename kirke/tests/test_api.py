"""kirke-api against the real Postgres: liveness, the bearer key and the closed intake."""
from __future__ import annotations

import httpx
import pytest

from app.api.main import app
from app.config.settings import settings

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
    body = {"token": "x" * 24}
    assert (await api.post("/unsubscribe", json=body)).status_code == 401
    assert (await api.post("/unsubscribe", json=body, headers={"Authorization": "Bearer wrong"})).status_code == 401
    monkeypatch.setattr(settings, "kirke_api_key", "")
    assert (await api.post("/unsubscribe", json=body, headers={"Authorization": "Bearer test-key"})).status_code == 503



async def test_requests_are_not_taken_yet(api):
    answer = await api.post("/requests", json=QUESTION, headers={"Authorization": "Bearer test-key"})
    assert answer.status_code == 503 and answer.json()["detail"] == "coming_soon"
    bad = await api.post("/requests", json={**QUESTION, "lang": "de"}, headers={"Authorization": "Bearer test-key"})
    assert bad.status_code == 422
