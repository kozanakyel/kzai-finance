"""Pilot C, measured: python -m exam.pilot_c <pilot-c folder> <pilot-b folder> <pilot-a folder>  ->  results/pilot_c.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import (
    batch,
    data,
    deepseek,
    lock_c,
    noise,
    pilot_a,
    prompts,
    score,
    score_b,
    score_c,
)

OUT = data.ROOT / "results" / "pilot_c.json"
ACTIONS = score_b.ACTIONS


def fill(rows: list[dict], nights: list[str], codes: list[str], runs: tuple[str, ...]) -> dict[str, np.ndarray]:
    """nights x people x runs, coded; -1 where nobody was asked or nothing valid came back."""
    shape = len(nights), len(codes), len(runs)
    cube = {"action": np.full(shape, -1), "answer": np.full(shape, -1)}
    for row in rows:
        night, code, run = row["id"].split("_")
        if night not in nights or run not in runs or code not in codes or not batch.valid(row["answer"]):
            continue
        spot = nights.index(night), codes.index(code), runs.index(run)
        cube["answer"][spot] = noise.CODES[batch.said(row["answer"])]
        cube["action"][spot] = ACTIONS.get(str(row["answer"].get("action")), -1)
    return cube


def shifts(cube: np.ndarray, names: dict[str, int], one: str, two: str) -> dict:
    """Share of each answer in both cells over the same people, and the change per night."""
    first, second = (cube[..., [score_c.RUNS.index(f"{cell}{i}") for i in (1, 2)]] for cell in (one, two))
    both = (first >= 0).any(axis=2) & (second >= 0).any(axis=2)

    def share(cells: np.ndarray, code: int) -> np.ndarray:
        known = (cells >= 0) & both[..., None]
        return ((cells == code) & known).sum(axis=(1, 2)) / known.sum(axis=(1, 2))

    return {name: {one: float(share(first, code).mean()), two: float(share(second, code).mean()),
                   "change": score.estimate(share(second, code) - share(first, code))} for name, code in names.items()}


def missing(rows: list[dict]) -> dict:
    asked: dict[str, dict[str, bool]] = {}
    for row in rows:
        run = row["id"].split("_")[2]
        key = "blank" if run.startswith("blank") else run
        asked.setdefault(key, {})
        asked[key][row["id"]] = asked[key].get(row["id"], False) or batch.valid(row["answer"])
    return {run: 1 - float(np.mean(list(found.values()))) for run, found in asked.items()}


def own_story_effect(story: np.ndarray, blank: np.ndarray) -> np.ndarray:
    """nights x people x 2 against nights x calls without a story: disagreement beyond repeat noise."""
    values = []
    for with_story, without in zip(story, blank):
        without = without[without >= 0]
        known = with_story[with_story >= 0]
        between = (known[:, None] != without[None, :]).mean()
        inside = (without[:, None] != without[None, :]).sum() / (len(without) * (len(without) - 1))
        values.append(between - (float(noise.differ(with_story[:, 0], with_story[:, 1])) + inside) / 2)
    return np.array(values)


def by_group(action: np.ndarray, groups: list[str]) -> dict:
    table = {}
    for name in sorted(set(groups)):
        cells = action[:, [g == name for g in groups]]
        known = cells[cells >= 0]
        table[name] = {a: float((known == code).mean()) for a, code in ACTIONS.items()}
    return table


def second_model(rows: list[dict], haiku_rows: list[dict], locked: dict) -> dict:
    nights = [n for n in locked["nights"] if any(row["id"].startswith(n) for row in rows)]
    codes = locked["people"]
    stories = ("story1", "story2")
    other, haiku = fill(rows, nights, codes, stories), fill(haiku_rows, nights, codes, (*stories, "blank1", "blank2"))
    blank_runs = tuple(f"blank{i}" for i in range(1, deepseek.BLANKS + 1))
    blank = fill(rows, nights, [prompts.BLANK], blank_runs)
    groups = [prompts.stack().homes[c].spec.archetype for c in codes]
    result = {"nights": nights, "carries": score_c.estimate(score_c.carries(haiku["action"][..., :2], other["action"])),
              "carries_answer": score.estimate(score_c.carries(haiku["answer"][..., :2], other["answer"]))}
    for name, cube, plain in (("deepseek", other, {k: v[:, 0] for k, v in blank.items()}),
                              ("haiku", haiku, {k: v[..., 2:].reshape(len(nights), -1) for k, v in haiku.items()})):
        result[name] = {
            kind: {"story_effect": score.estimate(own_story_effect(cube[kind][..., :2], plain[kind])),
                   "people_apart": score.estimate(score.people_apart(cube[kind][..., :2])),
                   "repeat_noise": float(noise.differ(cube[kind][..., 0], cube[kind][..., 1]).mean())}
            for kind in ("action", "answer")}
        result[name]["by_group"] = by_group(cube["action"][..., :2], groups)
        result[name]["no_story"] = {a: float((plain["action"][plain["action"] >= 0] == c).mean()) for a, c in ACTIONS.items()}
        said = cube["answer"][..., :2]
        result[name]["answers"] = {a: float((said[said >= 0] == c).mean()) for a, c in noise.CODES.items()}
    return result


def summary(rows: list[dict], today: list[dict], second: list[dict], haiku: list[dict], locked: dict) -> dict:
    nights = locked["pilot_nights"]
    codes = sorted({code for night in nights for code in locked["people"][night]["noposts"]})
    lost = {**missing(rows), **{f"deepseek_{k}": v for k, v in missing(second).items()}}
    if max(lost.values()) > pilot_a.MISSING_LIMIT:
        raise ValueError(f"more than 5% missing in a run: {lost}")
    cube = fill([*rows, *today], nights, codes, score_c.RUNS)
    pairs = {name: score_c.pair(cube["action"], *cells) for name, cells in score_c.PAIRS.items()}
    return {
        **{name: score_c.estimate(values) for name, values in pairs.items()},
        "by_night": {night: {name: float(v[i]) for name, v in pairs.items()} for i, night in enumerate(nights)},
        "answer_without_rule": {name: score.estimate(score_c.pair(cube["answer"], *cells)) for name, cells in score_c.PAIRS.items()},
        "shifts": {name: {"action": shifts(cube["action"], ACTIONS, *cells), "answer": shifts(cube["answer"], noise.CODES, *cells)}
                   for name, cells in score_c.PAIRS.items()},
        "second_model": second_model(second, haiku, locked["second_model"]),
        "missing": lost, "cost_usd": sum(batch.cost(row["usage"]) for row in rows),
    }


def main() -> None:
    folder, folder_b, folder_a = map(Path, sys.argv[1:4])
    calls = deepseek.Purse(folder / "deepseek")
    second = [row for row in calls.rows if not row["id"].startswith("size")]
    result = summary(batch.results(folder / "raw"), batch.results(folder_b), second, batch.results(folder_a), lock_c.check())
    result["deepseek_cost_usd"] = calls.spent
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
