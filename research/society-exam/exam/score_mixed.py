"""The numbers and the rule of the mixed-profile pilot. BUY or not, people x nights x repeats, nan for no valid answer."""
from __future__ import annotations

import numpy as np
from scipy import stats


def interval(mean: float, error: float, n: int) -> list[float]:
    half = float(stats.t.ppf(0.975, n - 1) * error)
    return [float(mean - half), float(mean + half)]


def judged(mean: float, over_people: list[float], over_nights: list[float]) -> dict:
    wider = max(over_people, over_nights, key=lambda x: x[1] - x[0])
    return {"mean": float(mean), "over_people": over_people, "over_nights": over_nights, "interval": wider,
            "seen": min(over_people[0], over_nights[0]) > 0}


def difference(more: np.ndarray, less: np.ndarray) -> dict:
    """How much more often `more` buys than `less`; every person and every night counts the same."""
    cell = np.nanmean(more, axis=2) - np.nanmean(less, axis=2)
    spread = lambda x: interval(x.mean(), x.std(ddof=1) / np.sqrt(len(x)), len(x))
    return judged(np.nanmean(cell), spread(np.nanmean(cell, axis=1)), spread(np.nanmean(cell, axis=0)))


def tie(person: np.ndarray) -> float:
    """One person, nights x repeats: how often two answers differ on different nights, minus on the same night."""
    buys, asked = np.nansum(person, axis=1), (~np.isnan(person)).sum(axis=1)
    twice = asked >= 2
    same = (2 * buys * (asked - buys))[twice] / (asked * (asked - 1))[twice]
    share, ok = buys[asked > 0] / asked[asked > 0], ~np.eye((asked > 0).sum(), dtype=bool)
    apart = share[:, None] * (1 - share[None, :]) + (1 - share[:, None]) * share[None, :]
    return float(apart[ok].mean() - same.mean())


def tied_to_the_night(buys: np.ndarray) -> dict:
    """Zero for a coin and for a person who always does the same. Nights are judged by leaving one out."""
    each = np.array([tie(p) for p in buys])
    left = np.array([np.mean([tie(np.delete(p, n, axis=0)) for p in buys]) for n in range(buys.shape[1])])
    n = len(left)
    return judged(each.mean(), interval(each.mean(), each.std(ddof=1) / np.sqrt(len(each)), len(each)),
                  interval(each.mean(), np.sqrt((n - 1) / n * ((left - left.mean()) ** 2).sum()), n))


def verdict(seen: dict[str, bool]) -> str:
    if not seen["poles"]:
        return "stop: the ten moments do not carry a profile"
    if not seen["second_side"]:
        return "drop: copy of the main type, or too small to see"
    if not seen["main_side"]:
        return "drop: the second side takes over, or the gap is too small to see"
    if not seen["tied_to_the_night"]:
        return "drop: a coin, not a person"
    if not seen["weight"]:
        return "a second side may be used, a percentage may not"
    return "the mix may be used for new lives, with weights"
