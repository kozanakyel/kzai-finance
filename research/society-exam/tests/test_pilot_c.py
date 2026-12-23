import json
from datetime import UTC, datetime

import numpy as np
import pytest
from exam import score_c

from tests.conftest import needs_record

pytest.importorskip("exam.prompts", reason="the live app's packages are not installed")     # puts the live app on the path
c = pytest.importorskip("exam.prompts_c")
deepseek = pytest.importorskip("exam.deepseek")
lock_c = pytest.importorskip("exam.lock_c")
pilot_c = pytest.importorskip("exam.pilot_c")

NIGHT, CODE = "2026-12-10", "FOMO-02"


def test_a_story_that_carries_over():
    same = np.tile(np.array([0, 1, 2, 0])[None, :, None], (3, 1, 2))
    assert (score_c.carries(same, same) > .5).all()
    everyone = np.ones_like(same)
    assert score_c.carries(everyone, everyone) == pytest.approx([0] * 3)


def test_only_people_asked_in_both_cells_count():
    cube = np.zeros((3, 4, len(score_c.RUNS)), dtype=int)
    cube[:, 0, score_c.RUNS.index("noloss1")] = -1
    cube[..., score_c.RUNS.index("noloss2")] = 1
    cube[:, 1:, score_c.RUNS.index("noloss1")] = 1
    assert score_c.pair(cube, "fresh", "noloss") == pytest.approx([1] * 3)


def test_the_purse_never_passes_its_stop(tmp_path):
    purse = deepseek.Purse(tmp_path)
    taken = 0
    while purse.take():
        taken += 1
    assert taken * deepseek.RESERVE_USD <= deepseek.STOP_USD < deepseek.CAP_USD
    purse.put({"id": "x", "cost": deepseek.RESERVE_USD})
    assert deepseek.Purse(tmp_path).spent == deepseek.RESERVE_USD and not purse.take()


def test_prices_and_peak_hours():
    usage = {"prompt_tokens": 1_000_000, "prompt_cache_hit_tokens": 400_000, "completion_tokens": 1_000_000}
    assert deepseek.cost(usage, False) == pytest.approx(.4 * .003 + .6 * .15 + .6)
    assert deepseek.cost(usage, True) == pytest.approx(2 * deepseek.cost(usage, False))
    assert deepseek.is_peak(datetime(2026, 12, 23, 9, 59, tzinfo=UTC))
    assert not deepseek.is_peak(datetime(2026, 12, 23, 10, 0, tzinfo=UTC))
    assert not deepseek.is_peak(datetime(2026, 12, 26, 9, 0, tzinfo=UTC))


@needs_record
def test_each_cell_changes_only_its_own_thing():
    day = {cell: json.loads(c.user_prompt(c.data.shown_prompts()[(CODE, NIGHT)], cell)) for cell in c.CELLS}
    today = json.loads(c.prompts_b.user_prompt(c.data.shown_prompts()[(CODE, NIGHT)], c.prompts_b.CELLS["today"]))

    def changed(one, two):
        return {k for k in one if one[k] != two[k]}
    assert changed(today, day["noposts"]) == {"feed", "seen_around"}
    assert changed(today, day["noleader"]) <= {"feed", "seen_around"}
    assert all(post["from"] != c.LEADER for post in day["noleader"]["feed"])
    assert changed(today, day["fresh"]) == {*c.DIARY, "my_journal"}
    assert changed(day["fresh"], day["noloss"]) <= {"wallet", "me"}
    assert day["noloss"]["wallet"]["equity_usd"] == today["wallet"]["equity_usd"]
    assert "My last weeks" not in c.system_prompt(NIGHT, CODE, "fresh")


@needs_record
def test_nothing_changed_since_the_lock():
    locked = lock_c.check()
    rows = [row for night in locked["pilot_nights"] for row in lock_c.requests_for(night, locked)]
    assert len({row["custom_id"] for row in rows}) == len(rows) == 2 * (347 + 100 + 246 + 246)
    assert len(locked["second_model"]["nights"]) == 10


@needs_record
def test_the_summary_reads_every_cell():
    locked = lock_c.check()

    def row(name, action):
        return {"id": name, "answer": {"outlook": {"tomorrow": "down"}, "action": action}, "usage": {}}
    rows = [row(r["custom_id"], "SELL" if "noloss" in r["custom_id"] else "HOLD")
            for night in locked["pilot_nights"] for r in lock_c.requests_for(night, locked)]
    today = [row(f"{night}_{code}_today{i}", "HOLD") for night in locked["pilot_nights"]
             for code in locked["people"][night]["noposts"] for i in (1, 2)]
    small = locked["second_model"]
    side = ["BUY", "SELL"]
    second = [row(f"{n}_{p}_story{i}", side[k % 2]) for n in small["nights"] for k, p in enumerate(small["people"]) for i in (1, 2)]
    second += [row(f"{n}_{c.prompts.BLANK}_blank{i}", "HOLD") for n in small["nights"] for i in range(1, 11)]
    haiku = [row(f"{n}_{p}_{run}", side[k % 2] if run.startswith("story") else "HOLD") for n in small["nights"]
             for k, p in enumerate(small["people"]) for run in ("story1", "story2", "blank1", "blank2")]
    result = pilot_c.summary(rows, today, second, haiku, locked)
    assert result["loss"]["mean"] == 1 and result["posts"]["mean"] == 0 and result["loss"]["seen"]
    assert result["shifts"]["loss"]["action"]["SELL"]["change"]["mean"] == 1
    assert result["second_model"]["carries"]["mean"] == pytest.approx(1 - 18 / 37)
    assert result["second_model"]["deepseek"]["action"]["story_effect"]["mean"] == pytest.approx(1)


def test_the_leader_split_counts_only_people_asked_without_the_post():
    after = pytest.importorskip("exam.pilot_c_after")
    cube = np.ones((2, 3, len(score_c.RUNS)), dtype=int)
    cube[0][:, [score_c.RUNS.index("today1"), score_c.RUNS.index("today2")]] = pilot_c.ACTIONS["BUY"]
    cube[:, 2, [score_c.RUNS.index("noleader1"), score_c.RUNS.index("noleader2")]] = -1
    found = after.split(cube, np.array([True, False]))
    assert found["leader_bought"] == {"nights": 1, "person_nights": 2, "buy_with_post": 1, "buy_without_post": 0}
    assert found["leader_did_not"]["buy_with_post"] == 0
