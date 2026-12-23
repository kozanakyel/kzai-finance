import gzip
import json

import pytest
from exam import data

from tests.conftest import needs_record


def test_a_changed_export_is_refused(tmp_path, monkeypatch):
    with gzip.open(tmp_path / "prices.jsonl.gz", "wt") as fh:
        fh.write(json.dumps({"close": 1}) + "\n")
    monkeypatch.setenv("EXAM_DATA", str(tmp_path))
    with pytest.raises(ValueError, match="not the frozen export"):
        data.read_rows("prices.jsonl.gz")


@needs_record
def test_the_record_is_45_nights_of_38_people():
    people = data.person_nights()
    assert len(data.runs()) == 45
    assert (people.groupby("night").persona_code.nunique() == data.N_PEOPLE).all()
    assert len(people) == 45 * data.N_PEOPLE
    assert data.runs().move_pct.notna().all()


@needs_record
def test_every_stored_prompt_belongs_to_a_live_person_night():
    people = data.person_nights()
    keys = set(zip(people.persona_code, people.simulation_date.str[:10]))
    assert set(data.shown_prompts()) <= keys
