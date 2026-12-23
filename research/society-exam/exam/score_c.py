"""The numbers of Pilot C and the rule: seen when the whole 95% interval over nights is above zero.

Haiku cells: how much more often buy, hold or sell differs between two cells than between two runs
of the same cell (excess disagreement), over the people who were asked in both.

Second model, on the texts of Pilot A: how much more often the two models agree on the action of the
same person than on the actions of two different people. Zero means the person does not matter across
models; a story that carries the behaviour gives a number above zero.
"""
from __future__ import annotations

import numpy as np

from exam import score

PAIRS = {"loss": ("fresh", "noloss"), "posts": ("today", "noposts"), "leader": ("today", "noleader"),
         "diary": ("today", "fresh")}
RUNS = tuple(f"{cell}{i}" for cell in ("today", "noposts", "noleader", "fresh", "noloss") for i in (1, 2))


def pair(cube: np.ndarray, one: str, two: str) -> np.ndarray:
    picked = np.stack([cube[..., RUNS.index(f"{cell}{i}")] for cell in (one, two) for i in (1, 2)], axis=-1)
    picked = np.where((picked < 0).any(axis=-1, keepdims=True), -1, picked)
    return score.story_effect(picked)


def carries(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """nights x people x runs for each model -> per night: agreement on the same person minus on two others."""
    values = []
    for one, two in zip(first, second):
        same, other = [], []
        for a in one.T:
            for b in two.T:
                known = (a[:, None] >= 0) & (b[None, :] >= 0)
                agree = (a[:, None] == b[None, :]) & known
                own = np.eye(len(a), dtype=bool)
                same.append(agree[own].sum() / known[own].sum())
                other.append(agree[~own].sum() / known[~own].sum())
        values.append(np.mean(same) - np.mean(other))
    return np.array(values)


def estimate(per_night: np.ndarray) -> dict:
    result = score.estimate(per_night)
    return {**result, "seen": result["low"] > 0}
