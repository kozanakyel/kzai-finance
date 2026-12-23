"""The numbers of Pilot B, the rule, and how often a real change would be seen.

Everything is a share of people, per night, over the people who were asked that night:

- scorecard: how much more often tomorrow's answer differs between "with" and "without the scorecard"
  than between two runs of the same prompt;
- true stop: the same excess, for BUY, HOLD or SELL, among people whose stop is silent;
- opt out: how many say "not_my_horizon" once they may. A plain share, no rule.

The rule needs no chosen size. Repeat noise is already subtracted, so zero means "no more than the
model changes by itself": the effect is seen when the whole 95% interval is above zero. The size and
the interval are always printed, so a small effect reads as small.
"""
from __future__ import annotations

import numpy as np

from exam import noise, score

RUNS = ("today1", "today2", "nocard1", "nocard2", "optional1", "stop1", "stop2")
ANSWERS = {**noise.CODES, "not_my_horizon": 4}
ACTIONS = {"BUY": 0, "HOLD": 1, "SELL": 2}


def pair(cube: np.ndarray, one: str, two: str) -> np.ndarray:
    """Excess disagreement per night between two cells, each asked twice."""
    picked = np.stack([cube[..., RUNS.index(f"{cell}{i}")] for cell in (one, two) for i in (1, 2)], axis=-1)
    picked = np.where((picked < 0).any(axis=-1, keepdims=True), -1, picked)      # only people with all four answers
    return score.story_effect(picked)


def scorecard(answer: np.ndarray) -> np.ndarray:
    return pair(answer, "today", "nocard")


def opt_out(answer: np.ndarray) -> np.ndarray:
    free = answer[..., RUNS.index("optional1")]
    return (free == ANSWERS["not_my_horizon"]).sum(axis=-1) / (free >= 0).sum(axis=-1)


def true_stop(action: np.ndarray) -> np.ndarray:
    return pair(action, "today", "stop")


def estimate(per_night: np.ndarray) -> dict:
    result = score.estimate(per_night)
    return {**result, "seen": result["low"] > 0}


def chances(moved: float, people: int, repeat: float, nights: int = 10, draws: int = 4000, seed: int = 1) -> dict:
    """How often the effect is seen when a share `moved` of the people truly answers otherwise.

    Two-way answers with repeat disagreement `repeat`."""
    rng = np.random.default_rng(seed)
    flip = (1 - np.sqrt(1 - 2 * repeat)) / 2               # chance of the rarer answer: 2p(1-p) = repeat
    affected = rng.random((draws, 1, people)) < moved
    runs = np.stack([rng.random((draws, nights, people)) < flip for _ in range(4)], axis=-1)
    runs[..., 2:] ^= affected[..., None]
    values = score.story_effect(runs.astype(int))
    half = noise.stats.t.ppf(0.975, nights - 1) * values.std(axis=1, ddof=1) / np.sqrt(nights)
    return {"measured": float(values.mean()), "half_width": float(half.mean()),
            "seen": float((values.mean(axis=1) > half).mean())}
