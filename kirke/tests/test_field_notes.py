import hmac
import json
from datetime import date, datetime, timezone

import httpx
import pytest

from app.api.main import app
from app.config.settings import settings
from app.workflows.deterministic.daily_mail import field_notes as desk, flow

DAY = date(2031, 12, 30)
RAW = dict(run=dict(heads_buy=1, heads_sell=0, heads_hold=0, flow_ratio=.004, verdict="neutral",
                    run_id="close-id", population_id="crowd-v3"),
           people=[dict(name="PRIVATE", evidence=[dict(source="my_pages.coin_news", quote="PRIVATE")] * 2)])
MAIL = dict(title="BTC at the close",
            note="BTC had {BTC.buyers} buyers at the close. The count includes completed orders and measures what the simulated crowd did today, separately from its views on tomorrow.")


def item(coin):
    slot = "{" + coin + ".buyers}"
    return dict(headline="Trading at the close", dek=f"The simulation recorded {slot} buyers.",
                story_type="orders", sources=[], observation=slot)


async def paper(endpoint, day, symbol):
    return "", dict(date=str(day) if symbol == "BTCUSDT" else "2026-12-29",
                    headlines=dict(coin_news=dict(headline="Market update")))


@pytest.mark.parametrize("mode", ["normal", "partial", "timeout"])
async def test_routes(monkeypatch, mode):
    calls = []

    async def request(key, prompt, payload):
        calls.append(key)
        assert "PRIVATE" not in payload
        markets = json.loads(payload)["markets"]
        assert markets["BTC"]["news"]["coin_news"]["citing"] == 1
        assert not markets["SOL"]["news"]
        if mode == "timeout":
            raise TimeoutError
        if key == "flash":
            return json.dumps(dict(SOL=item("SOL")))
        return json.dumps(dict(MAIL=MAIL, BTC=item("BTC"), SOL=item("BTC" if mode == "partial" else "SOL")))

    monkeypatch.setattr(desk, "kzai_get", paper)
    monkeypatch.setattr(desk.night_note, "request", request)
    monkeypatch.setattr(desk.night_note, "routes", lambda: ["haiku", "flash"])
    opening, source, pages = await desk.edition(DAY, [(s, RAW, [], None) for s in ("BTCUSDT", "SOLUSDT")])
    if mode == "timeout":
        assert "1 buyer and 0 sellers" in pages["BTC"]["dek"]
    assert calls == (["haiku"] if mode == "normal" else ["haiku", "flash"])
    assert pages["BTC"]["source"] == source == ("template" if mode == "timeout" else "haiku")
    assert pages["SOL"]["source"] == ("flash" if mode == "partial" else source)
    assert bool(opening) == (mode != "timeout")


async def test_outbox_and_http(monkeypatch):
    attempts = []

    async def market(day, symbol):
        return symbol, RAW, [], None

    async def send(mail, tag):
        attempts.append(mail)
        return "PRIVATE" if len(attempts) == 2 else None

    monkeypatch.setattr(flow, "_market", market)
    monkeypatch.setattr(flow, "mail_owner", send)
    monkeypatch.setattr(flow, "symbols", lambda: ["BTCUSDT"])
    monkeypatch.setattr(flow, "compose", lambda *a, **kw: dict(subject="PRIVATE"))
    monkeypatch.setattr(desk.night_note, "routes", lambda: [])
    monkeypatch.setattr(settings, "daily_mail_auto", True)
    monkeypatch.setattr(settings, "kirke_api_key", "desk")
    token = hmac.digest(b"desk", b"kzai.org/field-notes/read/v1", "sha256").hex()
    now = datetime(2031, 12, 31, 23, 59, tzinfo=timezone.utc)
    url = f"/field-notes/BTCUSDT/{DAY}"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get(url)).status_code == 401
        assert (await client.get(url, headers={"Authorization": "Bearer desk"})).status_code == 401
        client.headers["Authorization"] = "Bearer " + token
        assert (await flow.run_if_due(now))[0]["status"] == "pending"
        response = await client.get(url)
        assert response.status_code == 200 and "PRIVATE" not in response.text
        assert response.json()["run_id"] == "close-id"
        assert (await client.get(url.replace("BTC", "ETH"))).status_code == 404
        assert (await flow.run_if_due(now))[0]["status"] == "sent"
        assert (await client.get(url)).json() == response.json()
        assert attempts[0] == attempts[1]
