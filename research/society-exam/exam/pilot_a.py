"""Pilot A, measured: python -m exam.pilot_a <folder>  ->  results/pilot_a.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import batch, data, noise, score, settings

OUT = data.ROOT / "results" / "pilot_a.json"
MISSING_LIMIT = 0.05


def cubes(rows: list[dict], nights: list[str], codes: list[str]) -> dict[str, np.ndarray]:
    """nights x people x runs: answer codes (-1 missing), action, weekly chance (nan missing)."""
    shape = (len(nights), len(codes), len(batch.RUNS))
    answer, chance, action = np.full(shape, -1), np.full(shape, np.nan), np.full(shape, "", dtype="<U4")
    for row in rows:
        night, code, run = row["id"].split("_")
        if night not in nights or not batch.valid(row["answer"]):
            continue
        spot = nights.index(night), codes.index(code), batch.RUNS.index(run)
        outlook = row["answer"]["outlook"]
        answer[spot] = noise.CODES[outlook["tomorrow"]]
        value = outlook.get("chance_up_this_week")
        chance[spot] = value if isinstance(value, (int, float)) else np.nan
        action[spot] = str(row["answer"].get("action") or "")[:4]
    return {"answer": answer, "chance": chance, "action": action}


def summary(rows: list[dict], stored: dict) -> dict:
    nights, codes = stored["pilot_nights"], stored["people"]
    cube = cubes(rows, nights, codes)
    answer = cube["answer"]
    missing = (answer < 0).mean(axis=(0, 1))
    if missing.max() > MISSING_LIMIT:
        raise ValueError(f"more than 5% missing in a run: {missing.round(3).tolist()}")
    story, apart = score.story_effect(answer), score.people_apart(answer)
    differ, runs = noise.differ, batch.RUNS
    return {
        "story_effect": score.estimate(story),
        "people_apart": score.estimate(apart),
        "by_night": {n: {"story_effect": float(s), "people_apart": float(p)} for n, s, p in zip(nights, story, apart)},
        "repeat_noise": {"story": float(differ(answer[..., 0], answer[..., 1]).mean()),
                         "blank": float(differ(answer[..., 2], answer[..., 3]).mean())},
        "missing": dict(zip(runs, missing.round(4).tolist())),
        "answers": {run: {name: int((answer[..., i] == code).sum()) for name, code in noise.CODES.items()}
                    for i, run in enumerate(runs)},
        "actions": {run: {name: int((cube["action"][..., i] == name).sum()) for name in ("BUY", "HOLD", "SELL")}
                    for i, run in enumerate(runs)},
        "chance_up_week": {run: {"min": float(np.nanmin(c)), "mean": float(np.nanmean(c)), "max": float(np.nanmax(c)),
                                 "sd": float(np.nanstd(c))}
                           for i, run in enumerate(runs) for c in [cube["chance"][..., i]]},
        "models": sorted({row["model"] for row in rows if row.get("model")}),
        "cost_usd": sum(batch.cost(row["usage"]) for row in rows),
    }


def main() -> None:
    stored = settings.check()
    result = summary(batch.results(Path(sys.argv[1])), stored)
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
