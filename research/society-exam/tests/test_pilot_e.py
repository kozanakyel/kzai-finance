import json

import pytest

from tests.conftest import needs_record

prompts = pytest.importorskip("exam.prompts", reason="the live app's packages are not installed")
habits = pytest.importorskip("exam.habits")
e = pytest.importorskip("exam.prompts_e")
pilot_e = pytest.importorskip("exam.pilot_e")
lock_e = pytest.importorskip("exam.lock_e")

LOCKED = {"pilot_nights": ["n1", "n2", "n3"], "people": ["A", "B", "C", "D"], "edited": ["A", "B"]}
SIDES = dict(zip("ABCD", ("BUY", "SELL", "BUY", "SELL")))


def rows(edit):
    acts = {"story": lambda p, i: SIDES[p], "blank": lambda p, i: "HOLD", "edit": edit}
    return [{"id": f"{n}_{p}_{k}{i}", "answer": {"outlook": {"tomorrow": "down"}, "action": act(p, i)}, "usage": {}}
            for n in LOCKED["pilot_nights"] for p in "ABCD" for k, act in acts.items() for i in (1, 2)]


def judged(edit):
    return pilot_e.summary(rows(edit), LOCKED, ["g", "g", "h", "h"])["action"]


def test_people_who_stay_themselves():
    r = judged(lambda p, i: SIDES[p])
    assert r["edit_effect"]["mean"] == r["self_rise"]["mean"] == r["nothing_changed"]["mean"] == 0
    assert r["story_after_edit"]["mean"] == 1 and r["within_groups"]["edit"]["excess"]["mean"] == 1


def test_people_who_lose_their_character_and_people_who_turn_random():
    lost = judged(lambda p, i: "HOLD" if p in "AB" else SIDES[p])
    assert lost["edit_effect"]["mean"] == 1 and lost["story_after_edit"]["mean"] == 0 and lost["nothing_changed"]["mean"] == 0
    dice = judged(lambda p, i: "BUY" if i == 1 and p in "AB" else SIDES[p] if p in "CD" else "SELL")
    assert dice["self_rise"]["mean"] == 1


def test_the_two_edits_are_measured_on_the_same_people():
    import numpy as np
    after = pytest.importorskip("exam.pilot_e_after")
    full, large = [0, 0], [0, 1]
    night = [[*full, *full, *large, 2, 2], [*full, *full, *full, 2, 2], [1, 1, 1, 1, 1, 1, 2, 2], [1, 1, 1, 1, 1, 1, 2, 2]]
    r = after.summary({"action": np.array([night] * 3)}, np.array([True, True, False, False]), ["g", "g", "h", "h"], list("ABCD"))
    assert r["self_rise_16_people"]["chosen"]["mean"] == 0 and r["self_rise_16_people"]["large"]["mean"] == 0.5
    assert r["self_by_person"]["A"] == {"full": 0, "chosen": 0, "large": 1}


def test_only_the_edited_people_change_and_the_proposed_sentences_are_gone():
    proposal = json.loads((e.PATH.parent / "edit_proposal.json").read_text())["people"]
    assert set(proposal) == set(e.edits())
    for code in prompts.codes():
        if code not in proposal:
            assert e.system_prompt(code) == prompts.system_prompt(code)
            continue
        left = {p.strip() for p in habits.split(e.system_prompt(code))}
        assert not left & {s.removeprefix("Habits: ") for s in proposal[code]["sentences"]}
        assert (e.edits()[code]["label"] is None) == (proposal[code]["label"] is None)


@needs_record
def test_only_the_label_changes_in_the_evening():
    old, new = (json.loads(f("2026-12-10", "PANIC-01")) for f in (prompts.user_prompt, e.user_prompt))
    assert {k for k in old if old[k] != new[k]} == {"me"}
    assert {k for k in old["me"] if old["me"][k] != new["me"][k]} == {"backstory"}
    assert e.user_prompt("2026-12-10", "FOMO-03") == prompts.user_prompt("2026-12-10", "FOMO-03")
