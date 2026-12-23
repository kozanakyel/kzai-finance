"""Looks at Pilot C taken after its result was known: python -m exam.pilot_c_after <pilot-c> <pilot-b>  ->  results/pilot_c_after.json.

The nights are split by whether the leader's own live decision that night was a BUY.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from exam import batch, data, lock_c, pilot_c, prompts, prompts_c, score_c

OUT = data.ROOT / "results" / "pilot_c_after.json"


def cell(cube: np.ndarray, name: str) -> np.ndarray:
    return cube[..., [score_c.RUNS.index(f"{name}{i}") for i in (1, 2)]]


def split(cube: np.ndarray, bought: np.ndarray) -> dict:
    """Share of BUY with and without the leader's post, on nights the leader bought and on the others."""
    today, without = cell(cube, "today"), cell(cube, "noleader")
    asked = (without >= 0).any(axis=2)
    result = {}
    for name, nights in (("leader_bought", bought), ("leader_did_not", ~bought)):
        known = asked[nights]
        result[name] = {"nights": int(nights.sum()), "person_nights": int(known.sum()),
                        "buy_with_post": float((today[nights][known] == pilot_c.ACTIONS["BUY"]).mean()),
                        "buy_without_post": float((without[nights][known] == pilot_c.ACTIONS["BUY"]).mean())}
    return result


def group_table(cube: np.ndarray, groups: list[str], one: str, two: str) -> dict:
    table = {}
    first, second = cell(cube, one), cell(cube, two)
    for name in sorted(set(groups)):
        mine = [g == name for g in groups]
        a, b = first[:, mine], second[:, mine]
        both = (a >= 0).any(axis=2) & (b >= 0).any(axis=2)
        if both.any():
            table[name] = {"person_nights": int(both.sum()),
                           **{act: [float((x[both] == code).mean()) for x in (a, b)] for act, code in pilot_c.ACTIONS.items()}}
    return table


def main() -> None:
    folder, folder_b = map(Path, sys.argv[1:3])
    locked = lock_c.check()
    nights = locked["pilot_nights"]
    codes = sorted({code for night in nights for code in locked["people"][night]["noposts"]})
    cube = pilot_c.fill([*batch.results(folder / "raw"), *batch.results(folder_b)], nights, codes, score_c.RUNS)["action"]
    live = data.person_nights()
    leader = live[(live.persona_code == prompts_c.LEADER) & live.night.isin(pd.to_datetime(nights))].set_index("night")
    own = (leader.action == "BUY") & (leader.order_source == "decision")
    bought = np.array([bool(own[pd.Timestamp(n)]) for n in nights])
    groups = [prompts.stack().homes[c].spec.archetype for c in codes]
    result = {"leader_buy_nights": [n for n, b in zip(nights, bought) if b], "leader": split(cube, bought),
              "by_group": {name: group_table(cube, groups, *cells) for name, cells in score_c.PAIRS.items()}}
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result["leader"], indent=1), result["leader_buy_nights"])


if __name__ == "__main__":
    main()
