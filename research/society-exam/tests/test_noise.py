import numpy as np
import pytest
from exam import data, noise

from tests.conftest import needs_record


def answers(chance, nights=13, people=38, seed=3):
    """Reruns where each answer is redrawn with the given chance."""
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 2, size=(nights, people, 1))
    flips = rng.random((nights, people, noise.RUNS)) < chance
    return np.where(flips, 1 - base, base)


def test_without_noise_the_excess_is_the_share_of_affected_people():
    cube = answers(0)
    for kind in ("plan", "paired"):
        values = noise.excess(cube, noise.Design(kind, 10), affected=19, draws=5, seed=1)
        assert values == pytest.approx(0.5)


def test_no_effect_means_no_excess_on_average():
    for kind in ("plan", "paired"):
        values = noise.excess(answers(.2), noise.Design(kind, 10), affected=0, draws=2000, seed=1)
        assert abs(values.mean()) < .003


@needs_record
def test_asking_twice_narrows_the_interval():
    cube = noise.rerun_answers()
    assert cube.shape == (13, data.N_PEOPLE, noise.RUNS)
    written = noise.spread(cube, noise.DESIGNS["plan_10"], 0, draws=1000)
    paired = noise.spread(cube, noise.DESIGNS["paired_10"], 0, draws=1000)
    assert paired["half_width"] < written["half_width"]
