"""The two numbers of Pilot A.

Both use the answer for tomorrow (up, down, flat, unsure) and are shares of people, per night:

- story effect: how much more often a person's answer differs between "with story" and "without
  story" than between two runs of the same prompt;
- people apart: how much more often two different people differ, both with their story, than one
  person differs from themselves.

A story can move everyone the same way. Then the first number is large and the second is not:
one model in 38 costumes. Only both together speak for 38 different people.
"""
from __future__ import annotations

import numpy as np

from exam import noise

STORY_1, STORY_2, BLANK_1, BLANK_2 = range(4)


def story_effect(cube: np.ndarray) -> np.ndarray:
    """cube: nights x people x 4 runs of answer codes, -1 for no answer."""
    a, b, c, d = (cube[..., i] for i in range(4))
    between = (noise.differ(a, c) + noise.differ(a, d) + noise.differ(b, c) + noise.differ(b, d)) / 4
    return between - (noise.differ(a, b) + noise.differ(c, d)) / 2


def people_apart(cube: np.ndarray) -> np.ndarray:
    first, second = cube[..., STORY_1], cube[..., STORY_2]
    values = []
    for one, two in zip(first, second):
        grid = (one[:, None] != two[None, :]) & (one[:, None] >= 0) & (two[None, :] >= 0)
        known = (one[:, None] >= 0) & (two[None, :] >= 0)
        same = np.eye(len(one), dtype=bool)
        values.append(grid[~same].sum() / known[~same].sum() - grid[same].sum() / known[same].sum())
    return np.array(values)


def estimate(per_night: np.ndarray) -> dict:
    """Mean over nights with its 95% t interval, and the range of the mean without any single night."""
    n, mean = len(per_night), float(np.mean(per_night))
    half = float(noise.stats.t.ppf(0.975, n - 1) * np.std(per_night, ddof=1) / np.sqrt(n))
    others = [float(np.delete(per_night, i).mean()) for i in range(n)]
    return {"mean": mean, "low": mean - half, "high": mean + half, "nights": n,
            "without_one_night": [min(others), max(others)]}
