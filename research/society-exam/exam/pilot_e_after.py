"""Looked at after the result of Pilot E: the same 16 people under the chosen edit and under Pilot D's large one.

    python -m exam.pilot_e_after <project folder>      # writes results/pilot_e_after.json, no model call
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import batch, data, lock_e, noise, pilot_c, prompts, score, within_groups

RUNS = ("story1", "story2", "edit1", "edit2", "life1", "life2", "blank1", "blank2")
FULL, CHOSEN, LARGE, BLANK = (0, 1), (2, 3), (4, 5), (6, 7)


def summary(cube: dict[str, np.ndarray], edited: np.ndarray, groups: list[str], codes: list[str]) -> dict:
    action = cube["action"]
    few = action[:, edited]

    def own(runs):
        return noise.differ(few[..., runs[0]], few[..., runs[1]])

    def moved(runs):
        return score.estimate(score.story_effect(few[..., [*FULL, *runs]]))

    def apart(runs):
        return np.array(within_groups.within(action[..., [*runs]], groups)["excess_by_night"])
    return {
        "moved_16_people": {"chosen": moved(CHOSEN), "large": moved(LARGE)},
        "self_16_people": {name: float(own(runs).mean()) for name, runs in (("full", FULL), ("chosen", CHOSEN), ("large", LARGE), ("no_story", BLANK))},
        "self_rise_16_people": {"chosen": score.estimate(own(CHOSEN) - own(FULL)), "large": score.estimate(own(LARGE) - own(FULL))},
        "within_groups_change": {"chosen": score.estimate(apart(CHOSEN) - apart(FULL)), "large": score.estimate(apart(LARGE) - apart(FULL))},
        "self_by_person": {code: {name: float((few[:, i, a] != few[:, i, b]).mean()) for name, (a, b) in (("full", FULL), ("chosen", CHOSEN), ("large", LARGE))}
                           for i, code in enumerate(np.array(codes)[edited].tolist())},
    }


def main() -> None:
    folder, locked = Path(sys.argv[1]), lock_e.check()
    rows = [row for name in "ade" for row in batch.results(folder / f"pilot-{name}/raw")]
    codes = locked["people"]
    groups = [prompts.stack().homes[c].spec.archetype for c in codes]
    cube = pilot_c.fill(rows, locked["pilot_nights"], codes, RUNS)
    result = summary(cube, np.array([c in locked["edited"] for c in codes]), groups, codes)
    (data.ROOT / "results" / "pilot_e_after.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
