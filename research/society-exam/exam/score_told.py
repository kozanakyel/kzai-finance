"""The numbers and the rule of Shortcut #131, step 1. BUY or not, people x nights x repeats, nan for no valid answer."""
from __future__ import annotations

import numpy as np
from scipy import stats


def interval(values: np.ndarray) -> list[float]:
    half = float(stats.t.ppf(0.975, len(values) - 1) * values.std(ddof=1) / np.sqrt(len(values)))
    return [float(values.mean() - half), float(values.mean() + half)]


def judged(cell: np.ndarray) -> dict:
    """`cell` is people x nights. Seen: both 95% t intervals, over people and over nights, lie above 0."""
    over_people, over_nights = interval(np.nanmean(cell, axis=1)), interval(np.nanmean(cell, axis=0))
    wider = max(over_people, over_nights, key=lambda x: x[1] - x[0])
    return {"mean": float(np.nanmean(cell)), "over_people": over_people, "over_nights": over_nights, "interval": wider,
            "seen": min(over_people[0], over_nights[0]) > 0}


def gap(more: np.ndarray, less: np.ndarray) -> np.ndarray:
    return np.nanmean(more, axis=2) - np.nanmean(less, axis=2)


def measures(buys: dict[tuple[str, str], np.ndarray], careful_lives: np.ndarray) -> dict[str, dict]:
    out = {}
    for kind in ("feeling", "trade"):
        c, mc, mf, f = (buys[kind, mix] for mix in ("careful", "mostly_careful", "mostly_chasing", "chasing"))
        out[f"{kind}_poles"] = judged(gap(f, c))
        out[f"{kind}_second_side"] = judged(gap(mc, c))
        out[f"{kind}_weight"] = judged(gap(mf, mc))
        out[f"{kind}_own_direction"] = judged(np.where(careful_lives[:, None], gap(mc, c), gap(f, mf)))
    out["feeling_minus_trade_poles"] = judged(gap(buys["feeling", "chasing"], buys["feeling", "careful"])
                                              - gap(buys["trade", "chasing"], buys["trade", "careful"]))
    return out


def verdict(seen: dict[str, bool]) -> str:
    """First line that fits."""
    if not seen["feeling_poles"]:
        return ("stop: no sign of character without told trades; copying is the better explanation" if seen["trade_poles"]
                else "stop: neither half moves decisions alone")
    if not seen["feeling_second_side"]:
        return "stop: character is heard only when the whole life says it; three of ten is too little to see"
    return "propose step 2: the second side moves decisions without any told trade"
