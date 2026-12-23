"""Pilot D, measured: python -m exam.pilot_d <pilot-d raw> <pilot-a raw>  ->  results/pilot_d.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from exam import batch, data, noise, pilot_a, pilot_c, prompts, score, score_c

OUT = data.ROOT / "results" / "pilot_d.json"
RUNS = ("life1", "life2", "story1", "story2", "blank1", "blank2")
LIFE, STORY, BLANK = (0, 1), (2, 3), (4, 5)


def summary(rows: list[dict], locked: dict, groups: list[str]) -> dict:
    """rows: the new answers together with those of Pilot A."""
    nights, codes = locked["pilot_nights"], locked["people"]
    cube = pilot_c.fill(rows, nights, codes, RUNS)
    missing = {run: float((cube["answer"][..., i] < 0).mean()) for i, run in enumerate(RUNS)}
    if max(missing.values()) > pilot_a.MISSING_LIMIT:
        raise ValueError(f"more than 5% missing in a run: {missing}")
    result = {"missing": missing}
    for kind, values in cube.items():
        def against(one, two, values=values):
            return score.story_effect(values[..., [*one, *two]])
        per_night = {"character": against(LIFE, BLANK), "role": against(STORY, LIFE), "full_life": against(STORY, BLANK),
                     "people_apart": score.people_apart(values[..., [*LIFE, *BLANK]])}
        result[kind] = {name: score_c.estimate(found) for name, found in per_night.items()}
        result[kind]["same_person_as_full_life"] = score.estimate(score_c.carries(values[..., [*STORY]], values[..., [*LIFE]]))
        result[kind]["repeat_noise"] = {name: float(noise.differ(values[..., a], values[..., b]).mean())
                                        for name, (a, b) in (("life", LIFE), ("story", STORY), ("blank", BLANK))}
    action = cube["action"]
    result["by_group"] = {"life": pilot_c.by_group(action[..., LIFE], groups), "story": pilot_c.by_group(action[..., STORY], groups)}
    result["by_person"] = {code: {name: {a: float((action[:, i][:, [*runs]] == c).mean()) for a, c in pilot_c.ACTIONS.items()}
                                  for name, runs in (("life", LIFE), ("story", STORY))} for i, code in enumerate(codes)}
    said = cube["answer"]
    result["answers"] = {name: {a: float((said[..., [*runs]] == c).mean()) for a, c in noise.CODES.items()}
                         for name, runs in (("life", LIFE), ("story", STORY), ("blank", BLANK))}
    return result


def main() -> None:
    from exam import habits, lock_d
    locked = lock_d.check()
    new = batch.results(Path(sys.argv[1]))
    groups = [prompts.stack().homes[c].spec.archetype for c in locked["people"]]
    result = summary([*new, *batch.results(Path(sys.argv[2]))], locked, groups)
    marking = json.loads(habits.PATH.read_text())
    result |= {"cost_usd": sum(batch.cost(row["usage"]) for row in new), "marking_cost_usd": marking["cost_usd"],
               "sentences_taken_out": sum(map(len, marking["people"].values()))}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "by_person"}, indent=1))


if __name__ == "__main__":
    main()
