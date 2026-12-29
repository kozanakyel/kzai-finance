import json

import numpy as np
import pytest

w = pytest.importorskip("exam.within_roles", reason="the live app's packages are not installed")
from exam import data, within_groups

BUY, HOLD, SELL = 0, 1, 2
ROLES = ["big"] * 11 + ["small"] * 3


def drawn(p, nights=400, seed=1):
    """nights x people x 2 answers from one share of BUY per person; the rest HOLD."""
    return (np.random.default_rng(seed).random((nights, len(p), 2)) > np.array(p)[None, :, None]).astype(int)


def nights(*people):
    return np.array([people] * 3)


def test_unequal_noise_alone_moves_the_published_number_and_not_the_corrected_one():
    same_inside = drawn([0.5] * 11 + [1.0] * 3)
    old, new = within_groups.within(same_inside, ROLES)["excess"], w.score.estimate(w.gaps(same_inside, ROLES))
    assert old["low"] > 0.05
    assert new["low"] < 0 < new["high"] and abs(new["mean"]) < 0.01


def test_the_published_number_can_also_be_too_low():
    same_inside = drawn([1.0] * 11 + [0.5] * 3)
    assert within_groups.within(same_inside, ROLES)["excess"]["high"] < 0
    assert abs(w.gaps(same_inside, ROLES).mean()) < 0.01


def test_roles_of_one_size_give_the_published_number():
    answers, groups = np.random.default_rng(3).integers(0, 3, (6, 8, 2)), ["a"] * 4 + ["b"] * 4
    assert np.allclose(w.gaps(answers, groups), within_groups.within(answers, groups)["excess_by_night"], atol=5e-5)


def test_one_odd_person_adds_the_same_in_a_role_of_any_size():
    for odd in (0, 13):
        answers = np.full((2, 14, 2), HOLD)
        answers[:, odd] = SELL
        assert np.allclose(w.gaps(answers, ROLES), w.one_person(14))


def test_groups_that_differ_do_not_count_as_people_that_differ():
    assert w.gaps(nights((BUY, BUY), (BUY, BUY), (SELL, SELL), (SELL, SELL)), ["g", "g", "h", "h"]).tolist() == [0, 0, 0]


def test_a_person_with_one_missing_answer_leaves_both_terms():
    known = nights((BUY, SELL), (BUY, BUY), (HOLD, HOLD))
    with_missing = np.concatenate([known, nights((SELL, -1))], axis=1)
    assert np.array_equal(w.gaps(with_missing, ["g"] * 4), w.gaps(known, ["g"] * 3))


def test_a_missing_answer_is_never_a_different_one():
    answers = nights((BUY, BUY), (BUY, BUY), (-1, -1))
    assert w.gaps(answers, ["g"] * 3).tolist() == [0, 0, 0]
    assert within_groups.within(answers, ["g"] * 3)["excess"]["mean"] != 0      # what the published code would have said


def test_a_night_without_a_pair_in_some_role_has_no_gap():
    answers = np.full((2, 4, 2), HOLD)
    answers[0, 0, 1] = -1
    assert np.isnan(w.gaps(answers, ["g", "g", "h", "h"])).tolist() == [True, False]


def test_the_bounds_hold_every_filling_and_close_without_missing():
    rng = np.random.default_rng(5)
    whole = rng.integers(0, 3, (30, 14, 2))
    holed = np.where(rng.random(whole.shape) < 0.05, -1, whole)
    low, high = w.bounds(holed, ROLES)
    assert (low <= w.gaps(whole, ROLES) + 1e-12).all() and (w.gaps(whole, ROLES) <= high + 1e-12).all()
    assert np.allclose(w.bounds(whole, ROLES), w.gaps(whole, ROLES))


def test_weights_add_to_one_and_a_role_of_one_is_refused():
    assert all(sum(w.role_weights(ROLES, kind).values()) == pytest.approx(1) for kind in w.WEIGHTS)
    with pytest.raises(ValueError):
        w.role_weights(["a", "a", "b"])


def test_text_answers_are_refused():
    with pytest.raises(TypeError):
        w.gaps(nights(("BUY", "BUY"), ("BUY", "")), ["g", "g"])


def test_the_shuffle_sees_a_real_difference_and_not_a_noisy_role():
    apart = drawn([1.0] * 6 + [0.0] * 5 + [1.0] * 3, nights=10)
    alike = drawn([0.5] * 11 + [1.0] * 3, nights=10)
    assert w.shuffled(apart, ROLES, 500)["share_as_large"] < 0.01
    assert w.shuffled(alike, ROLES, 500)["share_as_large"] > 0.01


def test_the_stored_result_keeps_both_measures():
    stored = json.loads(w.OUT.read_text())
    ade = json.loads((data.ROOT / "results" / "within_groups.json").read_text())
    e = json.loads((data.ROOT / "results" / "pilot_e.json").read_text())
    for kind in ("action", "answer"):
        assert stored[kind]["full_life"]["published"]["excess"] == ade[kind]["full_life"]["all"]["excess"]
        assert stored[kind]["chosen_edit"]["published"]["excess"] == e[kind]["within_groups"]["edit"]["excess"]
        for name, sign in (("full_life", True), ("chosen_edit", True), ("no_story", False)):
            assert (stored[kind][name]["corrected"]["excess"]["low"] > 0) is sign
