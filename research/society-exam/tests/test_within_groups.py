import numpy as np
import pytest

w = pytest.importorskip("exam.within_groups", reason="the live app's packages are not installed")

GROUPS = ["g", "g", "h", "h"]


def nights(*people):
    """Three nights of the same answers; each person is a (first, second) pair."""
    return np.array([people] * 3)


def test_groups_that_differ_do_not_count_as_people_that_differ():
    same_inside = nights(("BUY", "BUY"), ("BUY", "BUY"), ("SELL", "SELL"), ("SELL", "SELL"))
    assert w.within(same_inside, GROUPS)["excess"]["mean"] == 0


def test_two_steady_people_of_one_group_who_disagree_count_fully():
    r = w.within(nights(("BUY", "BUY"), ("SELL", "SELL"), ("BUY", "BUY"), ("BUY", "BUY")), GROUPS, "g")
    assert r["people"] == 2 and r["others"] == 1 and r["self"] == 0


def test_a_person_who_changes_their_own_mind_is_taken_off():
    r = w.within(nights(("BUY", "SELL"), ("BUY", "SELL"), ("BUY", "BUY"), ("BUY", "BUY")), GROUPS, "g")
    assert r["others"] == 1 and r["self"] == 1 and r["excess"]["mean"] == 0
