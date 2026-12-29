"""Do people of the same role differ from each other? The corrected measure, beside the published one.

    python -m exam.within_roles <project folder>      # writes results/within_roles.json, no model call

``within_groups`` weighs a role by its pairs in one term, n(n-1), and by its people in the other, n. When
roles are not equally noisy that alone moves the number, even if everyone inside a role is the same. Here
each role gets its own gap first, and one weight per role is used for the whole gap:

    gap of a role  = how often two of its people differ - how often one of its people differs from themselves
    gap of a night = sum over roles of (people in the role / all people) x gap of the role

For one role the expected gap is half the mean squared distance between the choice shares of two of its
people: zero when all of them choose alike, however noisy they are, and never below zero. One person who
always chooses otherwise, in a role that otherwise agrees, adds 2 / all people, and nobody alone can add more.

Missing answers. A person counts on a night only with both answers valid, in both terms or in neither. Role
weights are fixed by the roster and never follow the missing. A night where a role has fewer than two such
people has no gap. ``bounds`` gives the lowest and highest gap the missing answers could have made.

``within_groups`` stays as it is: Pilot E's lock covers that file, and its numbers are published.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import (
    batch,
    data,
    lock_d,
    lock_e,
    pilot_c,
    pilot_e,
    pilot_e_after,
    prompts,
    score,
    within_groups,
)

OUT = data.ROOT / "results" / "within_roles.json"
CONDITIONS = {"full_life": (0, 1), "chosen_edit": (2, 3), "habits_out": (4, 5), "no_story": (6, 7)}   # places in pilot_e_after.RUNS
WEIGHTS = ("people", "pairs", "equal")      # the first is the measure, the others show how much the choice matters
SHUFFLES, SEED = 10_000, 65


def one_person(people: int) -> float:
    """The most one person can add to the expected gap while the others of the role choose alike."""
    return 2 / people


def role_weights(groups: list[str], kind: str = "people") -> dict[str, float]:
    sizes = {name: groups.count(name) for name in sorted(set(groups))}
    if min(sizes.values()) < 2:
        raise ValueError("a role with one person has nobody to differ from")
    raw = {name: {"people": n, "pairs": n * (n - 1), "equal": 1}[kind] for name, n in sizes.items()}
    return {name: value / sum(raw.values()) for name, value in raw.items()}


def terms(night: np.ndarray) -> tuple[float, float]:
    """One role, one night, people x 2: how often two people differ, how often one person does; nan without a pair."""
    known = night[(night >= 0).all(axis=1)]
    if len(known) < 2:
        return np.nan, np.nan
    differ = known[:, 0][:, None] != known[:, 1][None, :]
    me = np.eye(len(known), dtype=bool)
    return float(differ[~me].mean()), float(differ[me].mean())


def by_role(answers: np.ndarray, groups: list[str]) -> dict[str, np.ndarray]:
    """role -> nights x (others, self). ``answers`` is nights x people x 2, coded, -1 for no valid answer."""
    if not np.issubdtype(answers.dtype, np.integer):
        raise TypeError("coded answers only: a missing answer has to be -1")
    g = np.array(groups)
    return {name: np.array([terms(night[g == name]) for night in answers]) for name in sorted(set(groups))}


def gaps(answers: np.ndarray, groups: list[str], kind: str = "people") -> np.ndarray:
    """The gap of each night; nan for a night where some role has no pair."""
    weights = role_weights(groups, kind)
    return sum(weights[name] * (t[:, 0] - t[:, 1]) for name, t in by_role(answers, groups).items())


def bounds(answers: np.ndarray, groups: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Per night the lowest and highest gap that any filling of the missing answers could give (outer bounds)."""
    g, weights = np.array(groups), role_weights(groups)
    low, high = np.zeros(len(answers)), np.zeros(len(answers))
    for name, weight in weights.items():
        cell = answers[:, g == name]
        one, two = cell[..., 0][:, :, None], cell[..., 1][:, None, :]
        known, differ = (one >= 0) & (two >= 0), one != two
        me = np.eye(cell.shape[1], dtype=bool)
        least, most = differ & known, differ | ~known
        low += weight * (least[:, ~me].mean(axis=1) - most[:, me].mean(axis=1))
        high += weight * (most[:, ~me].mean(axis=1) - least[:, me].mean(axis=1))
    return low, high


def shuffled(answers: np.ndarray, groups: list[str], times: int = SHUFFLES, seed: int = SEED) -> dict:
    """The mean gap when the answers of a night are dealt again at random inside each role.

    If the people of a role choose alike, every such deal is as likely as the real one."""
    if (answers < 0).any():
        raise ValueError("written for complete answers")
    rng, g, real = np.random.default_rng(seed), np.array(groups), float(gaps(answers, groups).mean())
    total = np.zeros(times)
    for name, weight in role_weights(groups).items():
        cell = answers[:, g == name]
        nights, n = cell.shape[:2]
        me = np.eye(n, dtype=bool)
        for night in cell.reshape(nights, 2 * n):
            dealt = rng.permuted(np.tile(night, (times, 1)), axis=1).reshape(times, n, 2)
            differ = dealt[:, :, None, 0] != dealt[:, None, :, 1]
            total += weight * (differ[:, ~me].mean(axis=1) - differ[:, me].mean(axis=1)) / nights
    return {"highest_95": float(np.quantile(total, 0.95)), "highest": float(total.max()),
            "share_as_large": float((1 + (total >= real).sum()) / (1 + times))}


def without(answers: np.ndarray, groups: list[str], drop: np.ndarray) -> float:
    keep = ~drop
    return float(gaps(answers[:, keep], [name for name, k in zip(groups, keep) if k]).mean())


def measure(answers: np.ndarray, groups: list[str], codes: list[str]) -> dict:
    old, new = within_groups.within(answers, groups), {kind: gaps(answers, groups, kind) for kind in WEIGHTS}
    roles, g = by_role(answers, groups), np.array(groups)
    out = {
        "published": {"excess": old["excess"], "excess_by_night": old["excess_by_night"]},
        "corrected": {"excess": score.estimate(new["people"]), "excess_by_night": [round(float(x), 4) for x in new["people"]]},
        "other_weights": {kind: score.estimate(new[kind]) for kind in WEIGHTS[1:]},
        "from_the_weights_alone": float(old["excess"]["mean"] - new["pairs"].mean()),
        "shuffled": shuffled(answers, groups),
        "roles": {name: {"people": groups.count(name), "others": float(t[:, 0].mean()), "self": float(t[:, 1].mean()),
                         "excess": score.estimate(t[:, 0] - t[:, 1])} for name, t in roles.items()},
        "without_one_role": {name: without(answers, groups, g == name) for name in roles},
    }
    if min(groups.count(name) for name in roles) > 2:
        alone = {code: without(answers, groups, np.arange(len(codes)) == i) for i, code in enumerate(codes)}
        out["without_one_person"] = dict(sorted(alone.items(), key=lambda item: item[1])[:5])
    return out


def summary(cube: dict[str, np.ndarray], groups: list[str], codes: list[str]) -> dict:
    result: dict = {"weights": role_weights(groups), "one_person_at_most": one_person(len(groups)),
                    "missing": {kind: int((values < 0).sum()) for kind, values in cube.items()}}
    for kind, values in cube.items():
        cells = {name: values[..., [*runs]] for name, runs in CONDITIONS.items()}
        result[kind] = {name: measure(cell, groups, codes) for name, cell in cells.items()}
        full = gaps(cells["full_life"], groups)
        result[kind]["change_from_full_life"] = {name: score.estimate(gaps(cells[name], groups) - full)
                                                 for name in ("chosen_edit", "habits_out")}
    return result


def check_published(cube: dict[str, np.ndarray], groups: list[str]) -> None:
    """The raw answers have to give the published numbers to the last digit before anything new is written."""
    ade = json.loads((data.ROOT / "results" / "within_groups.json").read_text())
    e = json.loads(pilot_e.OUT.read_text())
    for kind, values in cube.items():
        for name, stored in (("full_life", ade[kind]["full_life"]["all"]), ("habits_out", ade[kind]["habits_out"]["all"]),
                             ("no_story", ade[kind]["no_story"]["all"]), ("chosen_edit", e[kind]["within_groups"]["edit"])):
            if within_groups.within(values[..., [*CONDITIONS[name]]], groups) != stored:
                raise ValueError(f"the raw answers do not give the published number: {kind}, {name}")


def load(folder: Path) -> tuple[dict[str, np.ndarray], list[str], list[str]]:
    locked, other = (json.loads(module.PATH.read_text()) for module in (lock_e, lock_d))
    if any(locked[key] != other[key] for key in ("people", "pilot_nights")):
        raise ValueError("Pilots D and E asked other people or nights")
    rows = [row for name in "ade" for row in batch.results(folder / f"pilot-{name}/raw")]
    codes = locked["people"]
    groups = [prompts.stack().homes[c].spec.archetype for c in codes]
    cube = pilot_c.fill(rows, locked["pilot_nights"], codes, pilot_e_after.RUNS)
    check_published(cube, groups)
    return cube, groups, codes


def main() -> None:
    cube, groups, codes = load(Path(sys.argv[1]))
    result = summary(cube, groups, codes)
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    for kind in cube:
        for name in CONDITIONS:
            for which in ("published", "corrected"):
                e = result[kind][name][which]["excess"]
                print(f"{kind:7}{name:12}{which:10}{100 * e['mean']:6.1f}  {100 * e['low']:5.1f} to {100 * e['high']:5.1f}")


if __name__ == "__main__":
    main()
