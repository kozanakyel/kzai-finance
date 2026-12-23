import json

import pytest

from tests.conftest import needs_record

batch = pytest.importorskip("exam.batch", reason="the live app's packages are not installed")


def test_cost_counts_every_kind_of_token():
    usage = {"input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000, "cache_read_input_tokens": 1_000_000,
             "output_tokens": 1_000_000, "service_tier": "batch"}
    assert batch.cost(usage) == pytest.approx(0.05 + 0.0625 + 0.005 + 0.25)


@pytest.mark.parametrize("text, good", [
    ('```json\n{"outlook": {"tomorrow": "unsure"}}\n```', True), ('{"outlook": {"tomorrow": "maybe"}}', False),
    ('{"outlook": "down"}', False), ("no idea", False)])
def test_only_a_listed_answer_counts(text, good):
    assert batch.valid(batch.answer_of(text)) is good


@needs_record
def test_a_night_is_what_the_settings_say():
    settings = pytest.importorskip("exam.settings")
    stored = settings.check()
    night = stored["pilot_nights"][0]
    rows = batch.requests_for(night, stored["people"])
    assert len(rows) == len({row["custom_id"] for row in rows}) == 152
    for row in rows:
        _, code, run = row["custom_id"].split("_")
        name = code if run.startswith("story") else batch.prompts.BLANK
        assert settings.digest(row["params"]) == stored["prompts"][night][name]


@needs_record
def test_sending_stops_at_the_spending_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "client", lambda: pytest.fail("must not reach the API"))
    monkeypatch.setattr(batch, "spent", lambda folder: 3.4)
    (tmp_path / "batches.json").write_text(json.dumps({}))
    with pytest.raises(SystemExit, match="stop"):
        batch.send(tmp_path, 1)
