"""Was the stop a person was shown really armed that night?

A fired stop goes silent until the open result is back above its level. The prompt still lists it.
This counts what was shown against what was true. It does not say whether the difference changed a decision.
"""
from __future__ import annotations

import pandas as pd

DUST_USD = 1.0


def silent(state: dict) -> bool:
    return "stop_loss" in (state.get("disarmed_reflexes") or [])


def joined(people: pd.DataFrame, prompts: dict[tuple[str, str], dict]) -> pd.DataFrame:
    """Own decisions with a stored prompt, with the shown stop next to the true state."""
    own = people[people.order_source == "decision"]
    keys = list(zip(own.persona_code, own.night.dt.strftime("%Y-%m-%d")))
    own = own[[key in prompts for key in keys]]
    seen = [prompts[key] for key in keys if key in prompts]
    stops = [(p.get("my_standing_orders") or {}).get("stop") for p in seen]
    result = [p["wallet"].get("unrealized_pnl_pct") for p in seen]
    return own.assign(
        holds=[(p["wallet"].get("units") or 0) > 0 for p in seen],
        shown=[s is not None for s in stops],
        silent=own.state_before.map(silent),
        past_level=[s is not None and r is not None and r <= s["at_pnl_pct"] for s, r in zip(stops, result)],
        told_it_fired=["stop_loss" in " ".join(p.get("my_experience") or []) for p in seen],
        rebalance_shown=[(p.get("my_standing_orders") or {}).get("rebalance") is not None for p in seen],
        leverage=[p["me"].get("leverage") or 1 for p in seen],
    )


def summary(people: pd.DataFrame, prompts: dict[tuple[str, str], dict]) -> dict:
    rows = joined(people, prompts)
    shown = rows[rows.holds & rows.shown]
    dead = shown[shown.silent]
    own = people[(people.order_source == "decision") & (people.units_before * people.close >= DUST_USD)]
    all_nights = own[own.state_before.map(silent)]
    return {
        "decisions_with_prompt": len(rows),
        "holders_shown_a_stop": len(shown),
        "of_these_silent": len(dead),
        "silent_people": int(dead.persona_code.nunique()),
        "silent_and_past_level": int(dead.past_level.sum()),
        "silent_and_told_it_fired_before": int(dead.told_it_fired.sum()),
        "armed_but_past_level": int((~shown.silent & shown.past_level).sum()),
        "silent_with_rebalance_shown": int(dead.rebalance_shown.sum()),
        "people_shown_leverage": int(rows[rows.leverage > 1].persona_code.nunique()),
        "all_45_nights": {"decisions": len(all_nights), "people": int(all_nights.persona_code.nunique())},
        "own_sells": {"silent": [int((dead.action == "SELL").sum()), len(dead)],
                      "armed": [int((shown[~shown.silent].action == "SELL").sum()), int((~shown.silent).sum())]},
    }
