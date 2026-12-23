"""Four behaviours next to published numbers for individual spot crypto investors.

Sources
- Kogan, Makarov, Niessner, Schoar, "Are cryptos different? Evidence from retail trading",
  Journal of Financial Economics 2024: active share of crypto holders per 1% price move.
- Weber et al., Cleveland Fed WP 26-16: US households in 2021, plans and beliefs of crypto owners.
The human numbers come from other people, periods and questions. They are a reference, not a target.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from exam import answers

HUMAN = {
    "slope_active_share": {"value": -0.016, "se": 0.030},
    "plans_of_owners": {"buy_more": 0.41, "keep": 0.30, "sell": 0.04},
    "dont_know_share": 0.54,        # expected one-year return
}


def nightly_active_change(people: pd.DataFrame) -> pd.DataFrame:
    """Coins bought or sold by tonight's own decisions, as % of the coins held that morning."""
    own = people[people.order_source == "decision"]
    bought = own.fill_units.fillna(0) * np.sign(own.action.map({"BUY": 1, "SELL": -1, "HOLD": 0}))
    held = people.groupby("night").units_before.sum()
    change = 100 * bought.groupby(own.night).sum().reindex(held.index, fill_value=0) / held
    return pd.DataFrame({"change_pct": change, "move_pct": people.groupby("night").move_pct.first()})


def slope(frame: pd.DataFrame) -> float:
    return float(np.polyfit(frame.move_pct, frame.change_pct, 1)[0])


def slope_interval(frame: pd.DataFrame, draws: int = 4000, seed: int = 1) -> tuple[float, float]:
    """95% bootstrap interval over nights."""
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(frame), size=(draws, len(frame)))
    values = [slope(frame.iloc[pick]) for pick in picks]
    low, high = np.percentile(values, [2.5, 97.5])
    return float(low), float(high)


def share_interval(rows: pd.DataFrame, flag: pd.Series, draws: int = 4000, seed: int = 1) -> tuple[float, float]:
    """95% interval of a share, resampling people, because one person's nights are not independent."""
    rng = np.random.default_rng(seed)
    per = pd.DataFrame({"hit": flag.astype(float), "n": 1.0}).groupby(rows.persona_code).sum().to_numpy()
    totals = per[rng.integers(0, len(per), size=(draws, len(per)))].sum(axis=1)
    low, high = np.percentile(totals[:, 0] / totals[:, 1], [2.5, 97.5])
    return float(low), float(high)


def summary(people: pd.DataFrame) -> dict:
    own = people[people.order_source == "decision"]
    asked = answers.asked(people)
    daily = nightly_active_change(people)
    calm = daily[daily.move_pct.abs() < 7]
    no_whales = nightly_active_change(people[~people.persona_code.str.startswith("WHALE")])
    chance = people.chance_up_week.dropna()
    fomo = own[own.archetype == "fomo_trader"]
    day = pd.cut(fomo.move_pct, [-np.inf, -1, 1, np.inf], labels=["down", "flat", "up"])
    return {
        "slope": {"value": slope(daily), "interval": slope_interval(daily), "nights": len(daily)},
        "slope_without_whales": {"value": slope(no_whales), "interval": slope_interval(no_whales)},
        "slope_without_jumps": {"value": slope(calm), "interval": slope_interval(calm), "nights": len(calm)},
        "actions": {a: {"share": float((own.action == a).mean()), "interval": share_interval(own, own.action == a)}
                    for a in ("BUY", "HOLD", "SELL")},
        "own_decisions": len(own),
        "unsure": {"share": float((asked.answer == "unsure").mean()),
                   "interval": share_interval(asked, asked.answer == "unsure")},
        "chance_up_week": {"answers": len(chance), "min": float(chance.min()), "max": float(chance.max()),
                           "sd": float(chance.std())},
        "fomo_buys": {k: [int((g.action == "BUY").sum()), len(g)] for k, g in fomo.groupby(day, observed=True)},
        "fomo_own_sells": int((fomo.action == "SELL").sum()),
        "human": HUMAN,
    }
