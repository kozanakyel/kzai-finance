"""The rule for the held-out nights (story 79), and how often it gives each verdict.

    python -m exam.decision_rule <project folder>     # writes results/decision_rule.json, no model call

The rule reads one number, the corrected gap for buy, hold or sell (``within_roles``), with its 95% t
interval over nights, against one threshold T fixed before the first answer:

    continue   the whole interval is above T
    stop       the whole interval is below T
    unclear    anything else, or more than 5% missing in a run, or a verdict the missing answers could change

An interval cannot be on both sides of T, so exactly one of the three holds. ``Unclear`` is an answer: no
nights are added afterwards. The owner approved T = 10 points on 29 Dec 2026. The missing-answer rule is
proposed with it, and the experiment is not approved: see DECISION_RULE.md.

The cost is simulated from the stored answers of Pilots A and E. Each person's choice shares on a night come
from their four answers; then a share of the answers is drawn from the role's pool of that night instead of
the person's own, which shrinks the true gap and leaves the role's behaviour alone.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from exam import data, noise, pilot_a, score, within_roles

OUT = data.ROOT / "results" / "decision_rule.json"
THRESHOLD = 0.10                # approved 29 Dec 2026; two people's worth: one person alone adds at most 2/38 = 5.3 points
THRESHOLDS = (0.05, THRESHOLD)      # 5 points was the other option
NIGHTS, SEED, DRAWS = 20, 65, 4000
TRUE_GAPS = (0.0, 0.025, 0.05, 0.075, 0.10, 0.125, 0.15, 0.20)       # the pilots: 0.24 and 0.22
CONTINUE, STOP, UNCLEAR = "continue", "stop", "unclear"


def side(per_night: np.ndarray, threshold: float) -> str:
    interval = score.estimate(per_night)
    if interval["low"] > threshold:
        return CONTINUE
    return STOP if interval["high"] < threshold else UNCLEAR


def verdict(answers: np.ndarray, groups: list[str], threshold: float) -> dict:
    """answers: nights x people x 2, coded, -1 for no valid answer."""
    missing = (answers < 0).mean(axis=(0, 1))
    if missing.max() > pilot_a.MISSING_LIMIT:
        return {"verdict": UNCLEAR, "why": "more than 5% missing in a run"}
    per_night = within_roles.gaps(answers, groups)
    kept = per_night[~np.isnan(per_night)]          # a night without a gap leaves the estimate, not the bounds
    if len(kept) < 2:
        return {"verdict": UNCLEAR, "why": "fewer than two nights with a gap", "nights_lost": len(per_night) - len(kept)}
    found = {side(values, threshold) for values in (kept, *within_roles.bounds(answers, groups))}
    same = len(found) == 1
    return {"verdict": found.pop() if same else UNCLEAR, "excess": score.estimate(kept), "nights_lost": len(per_night) - len(kept),
            "why": "the interval" if same else "the missing answers could change the verdict"}


def shares(answers: np.ndarray, choices: int = 3) -> np.ndarray:
    """nights x people x choices, from every answer a person gave that night."""
    return np.stack([(answers == c).mean(axis=2) for c in range(choices)], axis=-1)


def pooled(p: np.ndarray, groups: list[str]) -> np.ndarray:
    out, g = np.empty_like(p), np.array(groups)
    for name in set(groups):
        out[:, g == name] = p[:, g == name].mean(axis=1, keepdims=True)
    return out


def true_gaps(p: np.ndarray, groups: list[str]) -> np.ndarray:
    """The gap of each night if the shares were known: self-agreement minus agreement with a role mate."""
    g, total = np.array(groups), np.zeros(len(p))
    for name, weight in within_roles.role_weights(groups).items():
        q = p[:, g == name]
        n, agree = q.shape[1], np.einsum("nic,njc->nij", q, q)
        same = np.trace(agree, axis1=1, axis2=2)
        total += weight * (same / n - (agree.sum(axis=(1, 2)) - same) / (n * (n - 1)))
    return total


def draw(p: np.ndarray, nights: int, times: int, rng: np.random.Generator) -> np.ndarray:
    """times x nights x people x 2: nights picked with replacement, two answers per person."""
    edges = p[rng.integers(0, len(p), (times, nights))].cumsum(axis=-1)
    return (rng.random((*edges.shape[:-1], 2, 1)) > edges[..., None, :-1]).sum(axis=-1)


def simulated_gaps(p: np.ndarray, groups: list[str], nights: int, times: int, seed: int) -> np.ndarray:
    drawn, g = draw(p, nights, times, np.random.default_rng(seed)), np.array(groups)
    total = np.zeros(drawn.shape[:2])
    for name, weight in within_roles.role_weights(groups).items():
        cell = drawn[:, :, g == name]
        me = np.eye(cell.shape[2], dtype=bool)
        differ = cell[..., :, None, 0] != cell[..., None, :, 1]
        total += weight * (differ[..., ~me].mean(axis=-1) - differ[..., me].mean(axis=-1))
    return total


def outcomes(values: np.ndarray, threshold: float) -> dict[str, float]:
    """values: experiments x nights."""
    n, mean = values.shape[1], values.mean(axis=1)
    half = noise.stats.t.ppf(0.975, n - 1) * values.std(axis=1, ddof=1) / np.sqrt(n)
    go, no = float((mean - half > threshold).mean()), float((mean + half < threshold).mean())
    return {CONTINUE: go, STOP: no, UNCLEAR: 1 - go - no, "half_width": float(half.mean())}


def cost(p: np.ndarray, groups: list[str], nights: int = NIGHTS, times: int = DRAWS) -> dict:
    """For each true gap: how often the rule says what. The gap falls with the square of the person's own share."""
    whole, pool, table = float(true_gaps(p, groups).mean()), pooled(p, groups), {}
    for i, gap in enumerate(TRUE_GAPS):
        own = np.sqrt(gap / whole)
        values = simulated_gaps(own * p + (1 - own) * pool, groups, nights, times, SEED + i)
        table[f"{100 * gap:g}"] = {f"T={100 * t:g}": outcomes(values, t) for t in THRESHOLDS}
    return table


def false_alarm(groups: list[str], nights: int = 10, times: int = DRAWS) -> dict:
    """Everyone inside a role is the same, but the largest role is undecided and the others are steady, or the
    other way round. How often does each measure see a difference that is not there?"""
    g, largest = np.array(groups), max(set(groups), key=groups.count)
    sizes, result = {n: groups.count(n) for n in set(groups)}, {}
    pairs = within_roles.role_weights(groups, "pairs")
    for label, noisy in (("largest role undecided", g == largest), ("every other role undecided", g != largest)):
        p = np.where(noisy[:, None], [0.5, 0.5, 0.0], [0.0, 1.0, 0.0])[None].repeat(10, axis=0)
        drawn, old = draw(p, nights, times, np.random.default_rng(SEED)), np.zeros((times, nights))
        for name, n in sizes.items():
            cell = drawn[:, :, g == name]
            differ, me = cell[..., :, None, 0] != cell[..., None, :, 1], np.eye(n, dtype=bool)
            old += pairs[name] * differ[..., ~me].mean(axis=-1) - n / len(groups) * differ[..., me].mean(axis=-1)
        new = simulated_gaps(p, groups, nights, times, SEED)
        result[label] = {name: {"mean": float(v.mean()), "seen": outcomes(v, 0.0)[CONTINUE]}
                         for name, v in (("published", old), ("corrected", new))}
    return result


def night_correlation(per_night: np.ndarray) -> float:
    centred = per_night - per_night.mean()
    return float((centred[1:] * centred[:-1]).sum() / (centred ** 2).sum())


def main() -> None:
    cube, groups, codes = within_roles.load(Path(sys.argv[1]))
    action = cube["action"]
    edit = action[..., [*within_roles.CONDITIONS["chosen_edit"]]]
    p = shares(action[..., :4])
    result = {
        "state": "threshold approved by the owner on 2026-12-29; missing-answer rule proposed; experiment not approved",
        "threshold": THRESHOLD, "one_person_at_most": within_roles.one_person(len(codes)), "nights": NIGHTS,
        "on_pilot_e": {f"T={100 * t:g}": verdict(edit, groups, t)["verdict"] for t in THRESHOLDS},
        "night_sd": {name: float(within_roles.gaps(action[..., [*runs]], groups).std(ddof=1))
                     for name, runs in within_roles.CONDITIONS.items()},
        "next_night_correlation": {name: night_correlation(within_roles.gaps(action[..., [*runs]], groups))
                                   for name, runs in within_roles.CONDITIONS.items() if name != "no_story"},
        "cost": cost(p, groups), "false_alarm_10_nights": false_alarm(groups),
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
