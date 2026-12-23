import json

import numpy as np
import pytest
from exam import score_b

from tests.conftest import needs_record

pytest.importorskip("exam.prompts", reason="the live app's packages are not installed")     # puts the live app on the path
b = pytest.importorskip("exam.prompts_b")
lock_b = pytest.importorskip("exam.lock_b")

NIGHT, CODE = "2026-12-10", "CAUT-06"


def cube(**said):
    """3 nights x 4 people; every run answers 0 unless given."""
    runs = np.zeros((3, 4, len(score_b.RUNS)), dtype=int)
    for run, value in said.items():
        runs[..., score_b.RUNS.index(run)] = value
    return runs


def test_a_cell_that_always_answers_otherwise():
    assert score_b.scorecard(cube(nocard1=1, nocard2=1)) == pytest.approx([1] * 3)
    assert score_b.true_stop(cube(stop1=1, stop2=1)) == pytest.approx([1] * 3)


def test_opt_out_is_a_plain_share():
    assert score_b.opt_out(cube(optional1=4)) == pytest.approx([1] * 3)


def test_people_without_all_four_answers_are_left_out():
    runs = cube(stop1=1, stop2=1)
    runs[:, 0, score_b.RUNS.index("stop1")] = -1
    assert score_b.true_stop(runs) == pytest.approx([1] * 3)


@pytest.mark.parametrize("values, seen", [([.03, .04, .05], True), ([.0, .1, -.05], False)])
def test_the_rule_is_the_interval(values, seen):
    assert score_b.estimate(np.array(values))["seen"] is seen


def test_no_change_is_rarely_seen_and_a_large_one_mostly():
    assert score_b.chances(0, 35, .4, draws=500)["seen"] < .06
    assert score_b.chances(.5, 35, .4, draws=500)["seen"] > .9


def test_a_text_that_moved_is_an_error():
    with pytest.raises(ValueError, match="expected once"):
        b.swap("a a", [("a", "b")])


def message(cell):
    request = b.request(NIGHT, CODE, b.CELLS[cell])
    return "".join(part["text"] for part in request["system"]), json.loads(request["messages"][0]["content"])


@needs_record
def test_each_cell_changes_only_its_own_thing():
    system, day = message("today")
    assert day == {**b.data.shown_prompts()[(CODE, NIGHT)], "me": {**day["me"], "tools": None}}
    card_system, card = message("nocard")
    assert {k for k in day if day[k] != card[k]} == {"my_last_outlook", "my_experience"}
    assert "came_true" not in card["my_last_outlook"] and "came true" not in " ".join(card["my_experience"])
    assert "were right or wrong; you may" in system and "were right or wrong; you may" not in card_system
    free_system, free = message("optional")
    assert free == day and b.OPT_OUT in free_system and b.OPT_OUT not in system
    stop_system, stop = message("stop")
    assert stop_system == system and {k for k in day if day[k] != stop[k]} == {"my_standing_orders"}


@needs_record
def test_no_note_from_the_future():
    weeks, months = b.notes_before(CODE, NIGHT)
    assert len(weeks) == 8 and weeks[-1].startswith("Week 2026-11-30 to 2026-12-06")
    assert [m.split(":")[0] for m in months] == ["October 2026", "November 2026"]


@needs_record
def test_nothing_changed_since_the_lock():
    locked = lock_b.check()
    assert len(locked["pilot_nights"]) == 10
    rows = lock_b.requests_for(NIGHT, locked)
    assert len({row["custom_id"] for row in rows}) == len(rows) == 37 * 5 + 14 * 2


@needs_record
def test_the_summary_reads_every_cell():
    from exam import pilot_b
    locked = lock_b.check()
    rows = []
    for night in locked["pilot_nights"]:
        for name, runs in b.RUNS_PER_CELL.items():
            for code in locked["people"][night]["stop" if name == "stop" else "asked"]:
                answer = {"outlook": {"tomorrow": "not_my_horizon" if name == "optional" else "down",
                                      "chance_up_this_week": 40}, "action": "SELL" if name == "stop" else "HOLD"}
                rows += [{"id": f"{night}_{code}_{name}{i + 1}", "answer": answer, "usage": {}, "model": "m"}
                         for i in range(runs)]
    result = pilot_b.summary(rows, locked)
    assert result["scorecard"]["mean"] == 0 and result["scorecard"]["seen"] is False
    assert result["true_stop"]["mean"] == 1 and result["without_rule"]["opt_out"]["mean"] == 1
    assert result["answers"]["stop1"]["answers"] == sum(len(p["stop"]) for p in locked["people"].values())


def test_a_shift_compares_the_same_people():
    from exam import pilot_b
    runs = cube(stop1=1, stop2=1)
    runs[:, 0, [score_b.RUNS.index(r) for r in ("stop1", "stop2")]] = -1        # not asked in this cell
    runs[:, 0, :2] = 1
    change = pilot_b.shifts(runs, {"other": 1}, "stop")["other"]
    assert (change["today"], change["cell"], change["change"]["mean"]) == (0, 1, 1)
