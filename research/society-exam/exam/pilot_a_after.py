"""What people did in Pilot A: python -m exam.pilot_a_after <folder>  ->  results/pilot_a_after.json.

What people did with their money, next to what they said. The persona cards spell out trading habits,
so a large effect here can be a role that is followed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from exam import batch, data, noise, pilot_a, prompts, score, settings

OUT = data.ROOT / "results" / "pilot_a_after.json"
ACTIONS = {"BUY": 0, "HOLD": 1, "SELL": 2, "": -1}


def action_codes(action: np.ndarray) -> np.ndarray:
    return np.vectorize(ACTIONS.__getitem__)(action)


def by_group(action: np.ndarray, groups: list[str]) -> dict[str, dict[str, float]]:
    """Share of each action per archetype, both story runs; one line for both runs without a story."""
    table = {}
    for name in sorted(set(groups)):
        said = action[:, [g == name for g in groups], :2]
        table[name] = {a: float((said == a).mean()) for a in ("BUY", "HOLD", "SELL")}
    table["no_story"] = {a: float((action[..., 2:] == a).mean()) for a in ("BUY", "HOLD", "SELL")}
    return table


def main() -> None:
    stored = settings.check()
    nights, codes = stored["pilot_nights"], stored["people"]
    cube = pilot_a.cubes(batch.results(Path(sys.argv[1])), nights, codes)
    coded = action_codes(cube["action"])
    people = data.person_nights()
    live = people[(people.order_source == "decision") & people.night.isin(pd.to_datetime(nights))]
    result = {
        "action_story_effect": score.estimate(score.story_effect(coded)),
        "action_people_apart": score.estimate(score.people_apart(coded)),
        "action_repeat_noise": {"story": float(noise.differ(coded[..., 0], coded[..., 1]).mean()),
                                "blank": float(noise.differ(coded[..., 2], coded[..., 3]).mean())},
        "action_by_group": by_group(cube["action"], [prompts.stack().homes[c].spec.archetype for c in codes]),
        "live_actions_same_nights": live.action.value_counts(normalize=True).to_dict(),
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
