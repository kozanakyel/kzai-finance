"""How much do answers for tomorrow move when nothing changed, and what does that do to a pilot?

Outcome: how much more often do answers for tomorrow differ between "with story" and "without
story" than between two runs of the same prompt (excess disagreement, in shares of people).

Noise comes from the record: on 27 Nov the whole decide chain was rerun locally up to eight times
for 13 dates. Those were not exact repeats, so this noise is an upper bound. `quiet` copies one
run over part of the others, to see what a calmer model would give.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from exam import data

RUNS = 5                        # the first five reruns cover (nearly) every person
CODES = {"down": 0, "unsure": 1, "flat": 2, "up": 3}


@dataclass(frozen=True)
class Design:
    """`plan`: story and no story once each, noise from two repeats of another prompt.
    `paired`: story twice and no story twice, so noise is measured on the same prompts."""
    kind: str
    nights: int


def rerun_answers() -> np.ndarray:
    """nights x people x runs, coded; -1 where a rerun is missing."""
    rows = []
    for row in data.read_rows("decide-prompts-2026-11-23_12-22.jsonl.gz"):
        if row["environment"] == "server":
            continue
        payload = json.loads(row["input"]) if isinstance(row["input"], str) else row["input"]
        answer = json.loads(row["output"]) if isinstance(row["output"], str) else row["output"]
        if not isinstance(answer, dict) or "action" not in answer:
            continue
        prompt = json.loads(payload["prompt"])
        rows.append((row["startTime"], prompt["me"]["code"], prompt["market"]["date"], answer.get("outlook_tomorrow")))
    frame = pd.DataFrame(rows, columns=["time", "code", "date", "answer"]).sort_values("time")
    frame["run"] = frame.groupby(["code", "date"]).cumcount()
    frame = frame[frame.run < RUNS]
    dates, codes = sorted(frame.date.unique()), sorted(frame.code.unique())
    cube = np.full((len(dates), len(codes), RUNS), -1)
    for code, date, answer, run in frame[["code", "date", "answer", "run"]].itertuples(index=False):
        cube[dates.index(date), codes.index(code), run] = CODES.get(answer, -1)
    return cube


def repeat_disagreement(cube: np.ndarray) -> np.ndarray:
    """Per night: share of people whose answer differs between two runs, over all pairs of runs."""
    first, second = np.triu_indices(cube.shape[2], 1)
    a, b = cube[:, :, first], cube[:, :, second]
    both = (a >= 0) & (b >= 0)
    return ((a != b) & both).sum(axis=(1, 2)) / both.sum(axis=(1, 2))


def differ(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    both = (a >= 0) & (b >= 0)
    return ((a != b) & both).sum(axis=-1) / both.sum(axis=-1)


def excess(cube: np.ndarray, design: Design, affected: int, draws: int, seed: int,
           quiet: float = 0.0, some_nights: bool = False) -> np.ndarray:
    """draws x nights of the measured excess when `affected` people truly answer otherwise.

    `some_nights`: twice as many people are affected, but only on a random half of the nights."""
    rng = np.random.default_rng(seed)
    nights = rng.integers(0, len(cube), size=(draws, design.nights))
    order = rng.permuted(np.tile(np.arange(RUNS), (draws, design.nights, 1)), axis=2)[:, :, :4]
    picked = np.take_along_axis(cube[nights], order[:, :, None, :], axis=3)       # draws, nights, people, arms
    if quiet:
        copied = rng.random(picked.shape[:3]) < quiet
        picked = np.where(copied[..., None], picked[..., :1], picked)
    # the same people are affected on every night: down becomes unsure, everything else becomes down
    rank = rng.permuted(np.tile(np.arange(cube.shape[1]), (draws, 1)), axis=1)[:, None, :]
    if some_nights:
        moved = (rank < 2 * affected) & (rng.random((draws, design.nights, 1)) < 0.5)
    else:
        moved = rank < affected
    swapped = np.where(picked < 0, -1, np.where(picked == 0, 1, 0))
    a, b, c, d = (picked[..., i] for i in range(4))
    if design.kind == "plan":
        other = np.where(moved, swapped[..., 1], b)
        return differ(a, other) - differ(c, d)
    if design.kind != "paired":
        raise ValueError(design.kind)
    c, d = np.where(moved, swapped[..., 2], c), np.where(moved, swapped[..., 3], d)
    between = (differ(a, c) + differ(a, d) + differ(b, c) + differ(b, d)) / 4
    return between - (differ(a, b) + differ(c, d)) / 2


def spread(cube: np.ndarray, design: Design, affected: int, draws: int = 4000, seed: int = 1, **noise) -> dict:
    """What the design measures on average, and how wide its 95% interval is."""
    values = excess(cube, design, affected, draws, seed, **noise)
    half = stats.t.ppf(0.975, design.nights - 1) * values.std(axis=1, ddof=1) / np.sqrt(design.nights)
    return {"measured": float(values.mean()), "half_width": float(half.mean()),
            "interval_above_zero": float((values.mean(axis=1) > half).mean())}


AFFECTED = (0, 5, 10, 15, 20)       # people; one person is worth about one point of excess
DESIGNS = {
    "plan_10": Design("plan", 10),
    "plan_30": Design("plan", 30),
    "paired_10": Design("paired", 10),
    "paired_20": Design("paired", 20),
    "paired_30": Design("paired", 30),
}


def summary(cube: np.ndarray, draws: int = 4000) -> dict:
    noise = repeat_disagreement(cube)
    table = {name: {k: spread(cube, design, k, draws) for k in AFFECTED} for name, design in DESIGNS.items()}
    checks = {
        "calmer_model": {k: spread(cube, DESIGNS["paired_10"], k, draws, quiet=0.5) for k in AFFECTED},
        "story_matters_on_half_the_nights":
            {k: spread(cube, DESIGNS["paired_10"], k, draws, some_nights=True) for k in AFFECTED},
    }
    return {"rerun_dates": len(cube), "repeat_disagreement": float(noise.mean()),
            "repeat_disagreement_night_sd": float(noise.std(ddof=1)), "designs": table, "checks_on_paired_10": checks}
