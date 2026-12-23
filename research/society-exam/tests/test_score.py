import numpy as np
import pytest
from exam import score


def cube(story, blank, nights=10, seed=5):
    """story, blank: chance of answer 1 per person."""
    rng = np.random.default_rng(seed)
    chance = np.stack([story, story, blank, blank], axis=-1)
    return (rng.random((nights, len(story), 4)) < chance).astype(int)


def measured(answers):
    return score.estimate(score.story_effect(answers)), score.estimate(score.people_apart(answers))


def test_different_people():
    story, apart = measured(cube(np.repeat([0.02, 0.98], 19), np.full(38, .5)))
    assert story["low"] > .1 and apart["low"] > .1


def test_same_costume_for_everyone_is_not_38_people():
    story, apart = measured(cube(np.full(38, .98), np.full(38, .02)))
    assert story["low"] > .8 and abs(apart["mean"]) < .05


def test_stories_that_do_nothing():
    for result in measured(cube(np.full(38, .1), np.full(38, .1))):
        assert abs(result["mean"]) < .05


def test_a_missing_answer_is_left_out():
    answers = cube(np.full(38, .0), np.full(38, .0))
    answers[:, 0, 0] = -1
    assert score.story_effect(answers) == pytest.approx(0)
    assert score.people_apart(answers) == pytest.approx(0)
