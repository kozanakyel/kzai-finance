import json

import pytest
from exam import data

prompts = pytest.importorskip("exam.prompts", reason="the live app's packages are not installed")
habits = pytest.importorskip("exam.habits")


def test_every_sentence_of_the_proposal_stands_in_the_live_text():
    people = json.loads((data.ROOT / "texts" / "edit_proposal.json").read_text())["people"]
    for code, cut in people.items():
        pieces = [p.strip() for text in habits.life(code) for p in habits.split(text)]
        assert all(pieces.count(s) == 1 for s in cut["sentences"]), code
        assert cut["label"] is None or cut["label"] in prompts.stack().homes[code].spec.backstory
