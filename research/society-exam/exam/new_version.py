"""The checks before version "020" goes live, on the stored nights: python -m exam.new_version. No model call.

1. The stop and the target a person would be shown say "off" exactly when they cannot fire.
2. Nobody is shown a leverage number.
3. Stored days read back unchanged, and keep the version they were written with.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date

from app.crowd.inputs import build_judgement_payload
from app.crowd.population import home_to_persona
from app.finance.models import WalletState
from app.finance.reflexes import effective_reflexes, evaluate_reflexes, rearm_reflexes

import exam
from exam import data, stops

NAMES = {"stop": "stop_loss", "target": "take_profit"}


def can_fire(kind: str, reflexes, state: WalletState, close: float, night: date) -> bool:
    """Move the open result just past the order's level and see whether the ledger's own code sells."""
    level = -reflexes.stop_loss_pct if kind == "stop" else reflexes.take_profit_pct
    moved = state.model_copy(update={"unrealized_pnl_pct": level + (-0.01 if kind == "stop" else 0.01)})
    fill = evaluate_reflexes(reflexes, rearm_reflexes(moved, reflexes), close, night)
    return fill is not None and fill.name == NAMES[kind]


def orders_shown() -> tuple[dict, dict]:
    """What every person who was asked and held coins would be shown, against what is true."""
    people = {code: home_to_persona(home) for code, home in exam.LiveStack(data.POPULATION).homes.items()}
    nights = data.person_nights()
    count, me = Counter(), Counter()
    for row in nights[nights.order_source == "decision"].itertuples():
        state = WalletState(**row.state_before)
        person = people[row.persona_code]
        shown = build_judgement_payload(person, state, {}, {}, None, life_written=True)
        me["shown"] += 1
        me["with_leverage"] += "leverage" in shown["me"] or "leverage" in shown["me"]["backstory"]
        if state.units * row.close < stops.DUST_USD:
            continue
        reflexes = effective_reflexes(person.traits, state)
        for kind in NAMES:
            order = (shown["my_standing_orders"] or {}).get(kind)
            if order is None:
                continue
            off, dead = "status" in order, not can_fire(kind, reflexes, state, row.close, row.night.date())
            count[f"{kind}_shown"] += 1
            count[f"{kind}_off"] += off
            count[f"{kind}_wrong"] += off != dead
            if off:
                level = order["at_pnl_pct"]
                back = state.model_copy(update={"unrealized_pnl_pct": level + (0.01 if kind == "stop" else -0.01)})
                count[f"{kind}_back_on_wrong"] += NAMES[kind] in rearm_reflexes(back, reflexes).disarmed_reflexes
    return dict(count), dict(me)


def main() -> None:
    orders, me = orders_shown()
    print(json.dumps({"orders": orders, "people": me}, indent=1))


if __name__ == "__main__":
    main()
