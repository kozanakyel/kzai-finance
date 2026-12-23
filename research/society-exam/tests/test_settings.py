import json

import pandas as pd
import pytest

from tests.conftest import needs_record

settings = pytest.importorskip("exam.settings", reason="the live app's packages are not installed")
prompts = settings.prompts


def test_one_night_from_each_group_of_three():
    moves = pd.Series(range(30), index=[f"n{i:02d}" for i in range(30)], dtype=float)
    pilot, unused = settings.choose_nights(moves)
    assert sorted(int(n[1:]) // 3 for n in pilot) == list(range(10))
    assert len(unused) == 20 and not set(pilot) & set(unused)


@needs_record
def test_only_the_story_differs():
    with_story, without = (json.loads(prompts.user_prompt("2026-12-05", code)) for code in ("WHALE-02", None))
    assert {k for k in with_story if with_story[k] != without[k]} == {"me"}
    assert {k for k in with_story["me"] if with_story["me"][k] != without["me"][k]} == {"code", "backstory"}
    blank, story = prompts.system_prompt(None).split("\n\n---\n\n"), prompts.system_prompt("WHALE-02").split("\n\n---\n\n")
    assert blank[0] == story[0] and blank[-1] == story[-1] and len(story) > len(blank)
    assert not any("My last weeks" in part or "My months, as" in part for part in story)


@needs_record
def test_the_code_matches_the_settings():
    stored = settings.check()
    assert len(stored["pilot_nights"]) == 10 and len(stored["unused_nights"]) == 20
    assert all(len(night) == 39 for night in stored["prompts"].values())
