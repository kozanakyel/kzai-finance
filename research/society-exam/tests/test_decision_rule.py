import numpy as np
import pytest

d = pytest.importorskip("exam.decision_rule", reason="the live app's packages are not installed")
from exam import score, within_roles

ROLES = ["a"] * 11 + ["b"] * 9


def around(mean, spread=0.01):
    return mean + np.array([-spread, spread] * 10)


def test_the_three_verdicts():
    assert d.side(around(0.20), 0.10) == d.CONTINUE
    assert d.side(around(0.04), 0.10) == d.STOP           # there is a difference, but a small one
    assert d.side(around(0.10), 0.10) == d.UNCLEAR


def test_exactly_one_verdict_for_any_interval():
    rng = np.random.default_rng(2)
    for _ in range(300):
        values, t = rng.normal(rng.uniform(-0.1, 0.3), 0.08, 20), rng.uniform(0, 0.2)
        e = score.estimate(values)
        assert [e["low"] > t, e["high"] < t, e["low"] <= t <= e["high"]].count(True) == 1
        assert d.side(values, t) in (d.CONTINUE, d.STOP, d.UNCLEAR)


def far_apart():
    answers = np.zeros((20, 20, 2), dtype=int)
    answers[:, ::2] = 2
    return answers


def test_one_missing_answer_changes_nothing_and_many_stop_the_reading():
    answers = far_apart()
    assert d.verdict(answers, ROLES, 0.10)["verdict"] == d.CONTINUE
    answers[0, 0, 0] = -1
    assert d.verdict(answers, ROLES, 0.10)["verdict"] == d.CONTINUE
    answers[:3, :, 0] = -1
    assert d.verdict(answers, ROLES, 0.10)["verdict"] == d.UNCLEAR


def test_missing_answers_that_could_change_the_verdict_make_it_unclear():
    answers = np.zeros((20, 20, 2), dtype=int)
    answers[:, [0, 11]] = 2                               # one odd person in each role: a steady 20 points
    assert d.verdict(answers, ROLES, 0.22)["verdict"] == d.STOP
    answers[:18, 2, 0] = -1                               # 90% of one person's first answers, 4.5% of the run
    read = d.verdict(answers, ROLES, 0.22)
    assert read["excess"]["high"] < 0.22 and read["verdict"] == d.UNCLEAR


def test_true_gap_is_what_the_measure_gives_on_average():
    p = np.random.default_rng(4).dirichlet([1, 1, 1], (5, 20))
    values = d.simulated_gaps(p, ROLES, 20, 400, 1)
    assert values.mean() == pytest.approx(d.true_gaps(p, ROLES).mean(), abs=0.005)


def test_no_difference_is_almost_never_a_continue():
    pool = d.pooled(np.random.default_rng(4).dirichlet([1, 1, 1], (10, 20)), ROLES)
    assert d.true_gaps(pool, ROLES) == pytest.approx(0)
    assert d.outcomes(d.simulated_gaps(pool, ROLES, 20, 500, 1), 0.05)[d.CONTINUE] < 0.01


def test_nobody_alone_can_pass_the_approved_threshold():
    assert within_roles.one_person(38) < d.THRESHOLD
