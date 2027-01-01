import numpy as np
import pytest

score = pytest.importorskip("exam.score_told")
texts = pytest.importorskip("exam.prompts_told", reason="the live app's packages are not installed")
told = pytest.importorskip("exam.told")

CAREFUL = np.arange(12) < 6
PERSON = {"from": "X", "side": "careful", "line": "40, baker.", "life": "I bake bread.", "facts": "Money: I own some coins.",
          "chasing_in_70_30": [0, 3, 7], "careful_in_30_70": [1, 4, 8],
          "moments": [{"when": f"Day {i}.", **{k: {"careful": f"{k} calm {i}", "chasing": f"{k} hot {i}"} for k in ("both", "feeling", "trade")}} for i in range(10)]}


def buys(shares, seed=1):
    draw = np.random.default_rng(seed)
    return {(kind, mix): (draw.random((12, 10, 2)) < shares[kind][i]).astype(float) for kind in texts.KINDS for i, mix in enumerate(texts.MIXES)}


def test_planted_character_and_planted_copying_are_told_apart():
    character = score.measures(buys({"feeling": (0.02, 0.3, 0.7, 0.95), "trade": (0.02, 0.02, 0.02, 0.02)}), CAREFUL)
    copying = score.measures(buys({"feeling": (0.02, 0.02, 0.02, 0.02), "trade": (0.02, 0.3, 0.7, 0.95)}), CAREFUL)
    seen = lambda scores: {name: m["seen"] for name, m in scores.items()}
    assert score.verdict(seen(character)).startswith("propose") and character["feeling_minus_trade_poles"]["seen"]
    assert "copying" in score.verdict(seen(copying)) and not copying["feeling_poles"]["seen"]


def test_every_outcome_has_one_reading():
    said = {score.verdict({"feeling_poles": a, "trade_poles": b, "feeling_second_side": c}) for a in (0, 1) for b in (0, 1) for c in (0, 1)}
    assert len(said) == 4


def test_own_direction_takes_the_small_step_at_each_end_and_a_missing_answer_is_left_out():
    cells = {(k, m): np.full((12, 10, 2), v) for k in texts.KINDS for m, v in zip(texts.MIXES, (0.0, 0.1, 0.5, 1.0))}
    cells["feeling", "mostly_careful"][0, 0, 0] = np.nan
    assert score.measures(cells, CAREFUL)["feeling_own_direction"]["mean"] == pytest.approx(0.3)


def test_versions_differ_only_in_the_moments():
    for kind in ("both", *texts.KINDS):
        full = {mix: texts.moments(PERSON, kind, mix) for mix in texts.MIXES}
        assert [sum(a != b for a, b in zip(full["careful"], full[mix])) for mix in texts.MIXES] == [0, 3, 7, 10]
    assert texts.NOT_TOLD["both"] == ""


def test_each_cell_is_asked_twice_and_the_old_text_once():
    cells = list(told.ROUNDS.values())
    assert len(told.ROUNDS) == 17 and cells.count(("both", "mostly_careful")) == 1
    assert all(cells.count((k, m)) == 2 for k in texts.KINDS for m in texts.MIXES)


def test_a_second_try_fills_only_an_empty_answer(tmp_path, monkeypatch):
    row = lambda id, round, act: {"id": id, "round": round, "answer": {"action": act} if act else None}
    monkeypatch.setattr(told.batch, "results", lambda folder: [row("a", "again", "BUY"), row("a", "r", None), row("b", "again", "BUY"), row("b", "r", "HOLD")])
    found = told.answers(tmp_path)
    assert told.action(found["a"]) == "BUY" and told.action(found["b"]) == "HOLD"


def test_a_drop_made_by_one_kind_of_life_is_named():
    after = pytest.importorskip("exam.told_after")
    mixed = np.where(CAREFUL[:, None, None], 0.5, 1.0) * np.ones((12, 10, 2))
    found = after.split(np.ones((12, 10, 2)), mixed, CAREFUL)
    assert found["all"]["mean"] == 0.25 and found["part_of_the_drop_from_careful_lives"] == 1 and not found["chasing_lives"]["seen"]
