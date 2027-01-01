"""Looked at after the result of #131, step 1: thirty percent caution in a chasing past, split by where the life came from.

    python -m exam.told_after <folder> <folder of the #114 answers>      results/told_after.json

`both` is #114's own text, feeling and trade told together. No rule was locked for these numbers.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import batch, data, prompts_told, score_told, told

OUT = data.ROOT / "results" / "told_after.json"


def split(chasing: np.ndarray, mostly_chasing: np.ndarray, careful_lives: np.ndarray) -> dict:
    """How many points less three careful moments make people buy: everyone, and by the life they were given."""
    drop = score_told.gap(chasing, mostly_chasing)
    by_person = np.nanmean(drop, axis=1)
    return {"all": score_told.judged(drop), "chasing_lives": score_told.judged(drop[~careful_lives]),
            "careful_lives": score_told.judged(drop[careful_lives]),
            "part_of_the_drop_from_careful_lives": float(by_person[careful_lives].sum() / by_person.sum()),
            "by_person": by_person.tolist()}


def main(folder: Path, old: Path) -> None:
    people, days, found = prompts_told.people(folder), list(told.nights(folder)), told.answers(folder)
    before = {row["id"]: row for row in batch.results(old)}
    careful = np.array([p["side"] == "careful" for p in people.values()])

    def cell(kind: str, mix: str) -> np.ndarray:
        if kind == "both":
            return told.cube(before, list(people), days, [mix.replace("_", "") + repeat for repeat in "12"])
        return told.cube(found, list(people), days, [name for name, c in told.ROUNDS.items() if c == (kind, mix)])

    out = {kind: split(cell(kind, "chasing"), cell(kind, "mostly_chasing"), careful) for kind in ("feeling", "trade", "both")}
    OUT.write_text(json.dumps({"looked_at": "after the result", **out}, indent=1) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
