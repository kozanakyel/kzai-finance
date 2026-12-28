"""The crowd day hands over what the model received for every decision, and never depends on it — free tier."""
from __future__ import annotations

import json
from datetime import date

import pytest

from app.crowd import chain
from app.infra.model_inputs.parts import sha256
from app.infra.model_inputs.store import first_user_text, system_text
from app.people import decide_service
from tests.unit_tests.crowd.test_chain_reflexes import _Store
from tests.unit_tests.model_inputs.fake_provider import FakeProvider, claude, text
from tests.unit_tests.model_inputs.fixture_day import answer, models

pytestmark = pytest.mark.free
SYM, DAY = "BTCUSDT", date(2026, 10, 6)


class _KeepingStore(_Store):
    def __init__(self, reply=None) -> None:
        super().__init__(DAY, last_change=0.1)
        self.inputs: list | None = None
        self.reply = reply

    async def append_model_inputs(self, calls):
        self.inputs = calls
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply or []


@pytest.fixture
def server(monkeypatch):
    provider = FakeProvider(lambda path, body: claude(text(answer())))
    model = models(provider.url)
    monkeypatch.setattr(decide_service, "persona_model", lambda key: model)
    monkeypatch.setattr(chain.settings, "inputs_database_url", "postgresql://nobody@localhost/x_inputs")
    yield provider
    provider.close()


async def test_every_decision_is_handed_over_with_its_run(server) -> None:
    store = _KeepingStore()
    record = await chain.run_crowd_day(SYM, DAY, store, population_id="crowd-v2")
    _, days = store.runs[0]
    asked = {d.persona_code: d.input_hash for d in days if d.input_hash}
    assert len(asked) > 20 and {c.persona_code: c.input_hash for c in store.inputs} == asked
    assert {c.run_id for c in store.inputs} == {record.run_id}, "the id the stored run carries"
    for call in store.inputs:
        (sent,) = call.exchanges
        body = json.loads(sent.body)
        assert sha256(first_user_text(body).encode()) == asked[call.persona_code]
        assert "# Task: decide" in system_text(body)
    assert sorted(x.body for c in store.inputs for x in c.exchanges) == sorted(server.bodies)
    assert not any("model input" in w for w in record.warnings)


@pytest.mark.parametrize("reply", [RuntimeError("down"), ["The full model input of 3 of 30 decision(s) was not kept"]])
async def test_the_day_is_stored_when_the_inputs_are_not(server, reply) -> None:
    store = _KeepingStore(reply)
    record = await chain.run_crowd_day(SYM, DAY, store, population_id="crowd-v2")
    assert len(store.runs) == 1 and record.n_fallback == 0
    (warning,) = [w for w in record.warnings if "model input" in w]
    assert "down" not in warning, "warnings are public"


async def test_without_an_address_nothing_is_recorded(server, monkeypatch) -> None:
    monkeypatch.setattr(chain.settings, "inputs_database_url", "")
    store = _KeepingStore()
    await chain.run_crowd_day(SYM, DAY, store, population_id="crowd-v2")
    assert len(store.runs) == 1 and store.inputs is None
