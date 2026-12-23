"""Do people of the same group differ from each other? Read from the stored answers of Pilots A and D.

    python -m exam.within_groups <project folder>      # writes results/within_groups.json, no model call

Everyone had the same wallet, news and empty diary. For one night, ``others`` is how often two
different people of one group chose differently; ``self`` is how often one person chose differently
when asked the same thing twice. ``excess`` is the difference, with its 95% interval over nights.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import batch, data, lock_d, pilot_c, pilot_d, prompts, score

CONDITIONS = {"full_life": pilot_d.STORY, "habits_out": pilot_d.LIFE, "no_story": pilot_d.BLANK}


def within(answers: np.ndarray, groups: list[str], only: str | None = None) -> dict:
    """``answers`` is nights x people x 2; pairs are made inside each group, or inside ``only``."""
    g = np.array(groups)
    asked = np.ones(len(g), dtype=bool) if only is None else g == only
    me = np.eye(len(g), dtype=bool)
    pairs = (g[:, None] == g[None, :]) & ~me & asked[:, None]
    others, own = [], []
    for night in answers:
        differ = night[:, 0][:, None] != night[:, 1][None, :]
        others.append(differ[pairs].mean())
        own.append(differ[me & asked[:, None]].mean())
    excess = np.array(others) - np.array(own)
    return {"people": int(asked.sum()), "others": float(np.mean(others)), "self": float(np.mean(own)),
            "excess": score.estimate(excess), "excess_by_night": [round(float(x), 4) for x in excess]}


def summary(cube: dict[str, np.ndarray], groups: list[str]) -> dict:
    out: dict = {}
    for kind in ("action", "answer"):
        out[kind] = {name: {"all": within(cube[kind][..., [*runs]], groups),
                            **{g: within(cube[kind][..., [*runs]], groups, g) for g in sorted(set(groups))}}
                     for name, runs in CONDITIONS.items()}
    full, cut = (np.array([(night[:, a] != night[:, b]).mean() for night in cube["action"]])
                 for a, b in (pilot_d.STORY, pilot_d.LIFE))
    out["self_rise_when_habits_go"] = score.estimate(cut - full)
    return out


def main() -> None:
    folder, locked = Path(sys.argv[1]), lock_d.check()
    rows = [*batch.results(folder / "pilot-d/raw"), *batch.results(folder / "pilot-a/raw")]
    groups = [prompts.stack().homes[c].spec.archetype for c in locked["people"]]
    result = summary(pilot_c.fill(rows, locked["pilot_nights"], locked["people"], pilot_d.RUNS), groups)
    (data.ROOT / "results" / "within_groups.json").write_text(json.dumps(result, indent=1) + "\n")
    for name, table in result["action"].items():
        print(name, {k: round(100 * table["all"][k], 1) for k in ("others", "self")}, table["all"]["excess"])


if __name__ == "__main__":
    main()
