"""Pilot B, measured: python -m exam.pilot_b <folder>  ->  results/pilot_b.json."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

from exam import batch, data, lock_b, noise, pilot_a, score, score_b

OUT = data.ROOT / "results" / "pilot_b.json"


def cubes(rows: list[dict], locked: dict) -> dict[str, np.ndarray]:
    """nights x people x runs: answer and action codes (-1 missing or not asked), weekly chance (nan)."""
    nights = locked["pilot_nights"]
    codes = sorted({code for night in nights for code in locked["people"][night]["asked"]})
    shape = (len(nights), len(codes), len(score_b.RUNS))
    answer, action, chance = np.full(shape, -1), np.full(shape, -1), np.full(shape, np.nan)
    for row in rows:
        night, code, run = row["id"].split("_")
        said = batch.said(row["answer"])
        if said not in score_b.ANSWERS or (said == "not_my_horizon" and not run.startswith("optional")):
            continue
        spot = nights.index(night), codes.index(code), score_b.RUNS.index(run)
        answer[spot] = score_b.ANSWERS[said]
        action[spot] = score_b.ACTIONS.get(str(row["answer"].get("action")), -1)
        value = row["answer"]["outlook"].get("chance_up_this_week")
        chance[spot] = value if isinstance(value, (int, float)) else np.nan
    return {"answer": answer, "action": action, "chance": chance, "codes": np.array(codes)}


def against_one_run(cube: np.ndarray, run: str) -> np.ndarray:
    """Excess disagreement of a cell that was asked once: against both runs of today, minus today's own noise."""
    first, second, other = (cube[..., score_b.RUNS.index(r)] for r in ("today1", "today2", run))
    return (noise.differ(first, other) + noise.differ(second, other)) / 2 - noise.differ(first, second)


def shares(cube: np.ndarray, names: dict[str, int]) -> dict:
    table = {}
    for i, run in enumerate(score_b.RUNS):
        known = cube[..., i][cube[..., i] >= 0]
        table[run] = {"answers": int(known.size), **{name: float((known == code).mean()) for name, code in names.items()}}
    return table


def shifts(cube: np.ndarray, names: dict[str, int], cell: str) -> dict:
    """Change of each answer's share against today, over the same people, per night. Not part of the locked rule."""
    runs = [score_b.RUNS.index(r) for r in score_b.RUNS if r.startswith(cell)]
    asked = cube[..., runs[0]] >= 0

    def share(columns: list[int], code: int) -> np.ndarray:
        picked = cube[..., columns]
        known = (picked >= 0) & asked[..., None]
        return ((picked == code) & known).sum(axis=(1, 2)) / known.sum(axis=(1, 2))

    return {name: {"today": float(share([0, 1], code).mean()), "cell": float(share(runs, code).mean()),
                   "change": score.estimate(share(runs, code) - share([0, 1], code))} for name, code in names.items()}


STOP_IS_OFF = re.compile(r"stop[^.]{0,80}\b(off|already fired|silent|asleep|not (?:armed|live|active)|switched)\b"
                         r"|\boff\b[^.]{0,40}stop", re.IGNORECASE)


def writes_stop_is_off(rows: list[dict], locked: dict) -> dict:
    """Did the true status reach the text? Share of answers that say the stop is off, among the same people."""
    said = {"today": [], "stop": []}
    for row in rows:
        night, code, run = row["id"].split("_")
        if run[:-1] in said and code in locked["people"][night]["stop"]:
            said[run[:-1]].append(bool(STOP_IS_OFF.search(row.get("text") or "")))
    return {cell: float(np.mean(hits)) for cell, hits in said.items()}


def live_agreement(cube: dict, locked: dict) -> dict:
    """Today's cell, asked again, against what the person answered live that night."""
    people = data.person_nights()
    stored = {(c, n.strftime("%Y-%m-%d")): (o, a) for c, n, o, a in
              zip(people.persona_code, people.night, people.outlook_tomorrow, people.action)}
    same = {"answer": [], "action": []}
    for i, night in enumerate(locked["pilot_nights"]):
        for j, code in enumerate(cube["codes"]):
            if cube["answer"][i, j, 0] < 0:
                continue
            said, did = stored[(code, night)]
            same["answer"].append(score_b.ANSWERS.get(said) == cube["answer"][i, j, 0])
            same["action"].append(score_b.ACTIONS.get(did) == cube["action"][i, j, 0])
    return {name: float(np.mean(hits)) for name, hits in same.items()}


def summary(rows: list[dict], locked: dict) -> dict:
    cube = cubes(rows, locked)
    answer, action = cube["answer"], cube["action"]
    missing = {}
    for run in score_b.RUNS:
        asked = [row for row in rows if row["id"].endswith(f"_{run}")]
        got = int((answer[..., score_b.RUNS.index(run)] >= 0).sum())
        missing[run] = 1 - got / len(asked)
    if max(missing.values()) > pilot_a.MISSING_LIMIT:
        raise ValueError(f"more than 5% missing in a run: {missing}")
    judged = {"scorecard": score_b.scorecard(answer), "true_stop": score_b.true_stop(action)}
    plain = {"opt_out": score_b.opt_out(answer), "scorecard_on_action": score_b.pair(action, "today", "nocard"),
             "optional_on_action": against_one_run(action, "optional1"),
             "true_stop_on_answer": score_b.pair(answer, "today", "stop")}
    return {
        **{name: score_b.estimate(values) for name, values in judged.items()},
        "without_rule": {name: score.estimate(values) for name, values in plain.items()},
        "by_night": {night: {name: float(v[i]) for name, v in {**judged, **plain}.items()}
                     for i, night in enumerate(locked["pilot_nights"])},
        "repeat_noise": {kind: {cell: float(noise.differ(c[..., i], c[..., i + 1]).mean())
                                for cell, i in (("today", 0), ("nocard", 2), ("stop", 5))}
                         for kind, c in (("answer", answer), ("action", action))},
        "answers": shares(answer, score_b.ANSWERS), "actions": shares(action, score_b.ACTIONS),
        "chance_up_week": {run: float(np.nanmean(cube["chance"][..., i])) for i, run in enumerate(score_b.RUNS)},
        "shifts": {cell: {"answer": shifts(answer, score_b.ANSWERS, cell), "action": shifts(action, score_b.ACTIONS, cell)}
                   for cell in ("nocard", "optional", "stop")},
        "writes_stop_is_off": writes_stop_is_off(rows, locked),
        "same_as_live": live_agreement(cube, locked), "missing": missing,
        "models": sorted({row["model"] for row in rows if row.get("model")}),
        "cost_usd": sum(batch.cost(row["usage"]) for row in rows),
    }


def main() -> None:
    result = summary(batch.results(Path(sys.argv[1])), lock_b.check())
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
