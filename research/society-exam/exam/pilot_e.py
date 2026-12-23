"""Pilot E, measured: python -m exam.pilot_e <pilot-e raw> <pilot-a raw>  ->  results/pilot_e.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import (
    batch,
    data,
    noise,
    pilot_a,
    pilot_c,
    prompts,
    score,
    score_c,
    within_groups,
)

OUT = data.ROOT / "results" / "pilot_e.json"
RUNS = ("edit1", "edit2", "story1", "story2", "blank1", "blank2")
EDIT, STORY, BLANK = (0, 1), (2, 3), (4, 5)


def summary(rows: list[dict], locked: dict, groups: list[str]) -> dict:
    """rows: the new answers together with those of Pilot A."""
    nights, codes = locked["pilot_nights"], locked["people"]
    cube = pilot_c.fill(rows, nights, codes, RUNS)
    missing = {run: float((cube["answer"][..., i] < 0).mean()) for i, run in enumerate(RUNS)}
    if max(missing.values()) > pilot_a.MISSING_LIMIT:
        raise ValueError(f"more than 5% missing in a run: {missing}")
    changed = np.array([code in locked["edited"] for code in codes])
    result = {"missing": missing}
    for kind, values in cube.items():
        def against(one, two, who, values=values):
            return score_c.estimate(score.story_effect(values[:, who][..., [*one, *two]]))

        def own(runs, who, values=values):
            return noise.differ(values[:, who][..., runs[0]], values[:, who][..., runs[1]])
        everyone = np.ones(len(codes), dtype=bool)
        result[kind] = {
            "edit_effect": against(STORY, EDIT, changed),
            "nothing_changed": against(STORY, EDIT, ~changed),
            "story_after_edit": against(EDIT, BLANK, changed),
            "story_before_edit": against(STORY, BLANK, changed),
            "people_apart": score_c.estimate(score.people_apart(values[..., [*EDIT, *BLANK]])),
            "within_groups": {name: within_groups.within(values[..., [*runs]], groups) for name, runs in (("edit", EDIT), ("story", STORY))},
            "self_rise": score.estimate(own(EDIT, changed) - own(STORY, changed)),
            "self": {name: {who: float(own(runs, mask).mean()) for who, mask in (("edited", changed), ("others", ~changed), ("all", everyone))}
                     for name, runs in (("edit", EDIT), ("story", STORY))},
        }
    action, said = cube["action"], cube["answer"]
    result["by_group"] = {name: pilot_c.by_group(action[..., runs], groups) for name, runs in (("edit", EDIT), ("story", STORY))}
    result["by_person"] = {code: {name: {a: float((action[:, i][:, [*runs]] == c).mean()) for a, c in pilot_c.ACTIONS.items()}
                                  for name, runs in (("edit", EDIT), ("story", STORY))} for i, code in enumerate(codes)}
    result["answers"] = {name: {a: float((said[:, changed][..., [*runs]] == c).mean()) for a, c in noise.CODES.items()}
                         for name, runs in (("edit", EDIT), ("story", STORY), ("blank", BLANK))}
    return result


def main() -> None:
    from exam import lock_e
    locked = lock_e.check()
    new = batch.results(Path(sys.argv[1]))
    groups = [prompts.stack().homes[c].spec.archetype for c in locked["people"]]
    result = summary([*new, *batch.results(Path(sys.argv[2]))], locked, groups)
    result["cost_usd"] = sum(batch.cost(row["usage"]) for row in new)
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "by_person"}, indent=1))


if __name__ == "__main__":
    main()
