import json
import re

import pytest

from tests.conftest import needs_record

prompts = pytest.importorskip("exam.prompts", reason="the live app's packages are not installed")
habits = pytest.importorskip("exam.habits")
d = pytest.importorskip("exam.prompts_d")
pilot_d = pytest.importorskip("exam.pilot_d")
lock_d = pytest.importorskip("exam.lock_d")

LOCKED = {"pilot_nights": ["n1", "n2", "n3"], "people": ["A", "B", "C", "D"]}


def rows(life):
    side = dict(zip("ABCD", ("BUY", "SELL", "BUY", "SELL")))
    acts = {"story": side.get, "blank": lambda _: "HOLD", "life": life}
    return [{"id": f"{n}_{p}_{k}{i}", "answer": {"outlook": {"tomorrow": "down"}, "action": act(p)}, "usage": {}}
            for n in LOCKED["pilot_nights"] for p in "ABCD" for k, act in acts.items() for i in (1, 2)]


def test_a_read_out_role_and_a_character_give_opposite_numbers():
    role = pilot_d.summary(rows(lambda _: "HOLD"), LOCKED, ["g"] * 4)["action"]
    assert role["character"]["mean"] == 0 and role["role"]["mean"] == 1
    kept = pilot_d.summary(rows(dict(zip("ABCD", ("BUY", "SELL", "BUY", "SELL"))).get), LOCKED, ["g"] * 4)["action"]
    assert kept["character"]["mean"] == 1 and kept["role"]["mean"] == 0 and kept["people_apart"]["mean"] > 0


def test_pieces_join_back_and_nothing_else_is_lost():
    for code in prompts.codes():
        pieces = habits.pieces(code)
        assert "".join(pieces) == habits.BREAK.join(habits.life(code))
        assert d.marked()[code] <= {p.strip() for p in pieces if habits.is_unit(p)}


def test_the_role_is_gone_from_the_text():
    for code in prompts.codes():
        assert not re.search(r"(FOMO|PANIC|WHALE|CAUT|METH|SPEC)-\d\d|fomo-chat", d.system_prompt(code), re.IGNORECASE)
    assert "frightening post" not in d.system_prompt("PANIC-01") and "Mike carried me" in d.system_prompt("PANIC-01")


@needs_record
def test_only_the_label_and_the_name_change_in_the_evening():
    night = "2026-12-10"
    old, new = (json.loads(f(night, "PANIC-01")) for f in (prompts.user_prompt, d.user_prompt))
    assert {k for k in old if old[k] != new[k]} == {"me"}
    assert {k for k in old["me"] if old["me"][k] != new["me"][k]} == {"code", "backstory"}


@needs_record
def test_nothing_changed_since_the_lock():
    locked = lock_d.check()
    ids = [r["custom_id"] for n in locked["pilot_nights"] for r in lock_d.requests_for(n, locked)]
    assert len(set(ids)) == len(ids) == 760
