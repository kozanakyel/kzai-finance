"""Lock Pilot B before any paid call: python -m exam.lock_b  ->  locks/pilot_b.json, once.

The file fixes the nights, the people, the rule, the request settings and a SHA-256 of every
prompt and of the code that judges. `check()` fails when anything no longer matches it.
"""
from __future__ import annotations

import hashlib
import json

from exam import data, prompts, prompts_b, settings

PATH = data.ROOT / "locks" / "pilot_b.json"
JUDGES = ("exam/score_b.py", "exam/score.py", "exam/noise.py", "exam/prompts_b.py")
NIGHT_ESTIMATE = 0.30       # dollars; about 200 calls a night, from counted tokens and the cache use of Pilot A


def people_of(night: str, cell: str) -> list[str]:
    return prompts_b.silent_stops().get(night, []) if cell == "stop" else prompts_b.asked()[night]


def content() -> dict:
    nights = settings.check()["pilot_nights"]
    return {
        "question": "What do we impose on people with the scorecard, the forced question and a stop shown as live?",
        "nights_from": "the ten nights of Pilot A; the 20 unused nights stay unused",
        "pilot_nights": nights,
        "cells": {name: vars(cell) for name, cell in prompts_b.CELLS.items()},
        "runs_per_cell": prompts_b.RUNS_PER_CELL,
        "people": {night: {"asked": people_of(night, "today"), "stop": people_of(night, "stop")} for night in nights},
        "judged": {
            "scorecard": "excess disagreement in tomorrow's answer, with and without the scorecard",
            "true_stop": "excess disagreement in BUY, HOLD or SELL among people whose stop is silent",
        },
        "rule": {
            "seen": "the whole 95% interval is above 0",
            "not_seen": "anything else; the upper end of the interval says how large it could still be",
            "why": "repeat noise is already subtracted, so 0 means the answer changes no more than the model does by itself; "
                   "no data says which size matters, so none is chosen and the size is always printed",
            "interval": "95% t interval over nights",
        },
        "missing": "a failed or expired request is sent once more; an answer without a valid outlook stays missing; "
                   "more than 5% missing in one run stops the pilot",
        "reported_without_rule": ["share saying not_my_horizon in the optional run", "share of each answer per run", "action in every run",
                                     "chance_up_this_week", "today's cell against the stored live answer"],
        "status": "exploratory: no result changes the live crowd by itself",
        "spending_stop_usd": 3.3,
        "request": prompts.REQUEST,
        "judges": {name: hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() for name in JUDGES},
        "prompts": {night: {name: {code: settings.digest(prompts_b.request(night, code, cell))
                                   for code in people_of(night, name)}
                            for name, cell in prompts_b.CELLS.items()} for night in nights},
    }


def check() -> dict:
    locked = json.loads(PATH.read_text())
    now = json.loads(json.dumps(content()))
    changed = [key for key in now if now[key] != locked.get(key)]
    if changed:
        raise ValueError(f"no longer what was locked: {', '.join(changed)}")
    return locked


def requests_for(night: str, locked: dict) -> list[dict]:
    rows = []
    for name, cell in prompts_b.CELLS.items():
        for code in locked["people"][night]["stop" if name == "stop" else "asked"]:
            params = prompts_b.request(night, code, cell)
            rows += [{"custom_id": f"{night}_{code}_{name}{i}", "params": params} for i in range(1, prompts_b.RUNS_PER_CELL[name] + 1)]
    return rows


def main() -> None:
    if PATH.exists():
        check()
        print(f"already locked and unchanged: {PATH}")
        return
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text(json.dumps(content(), indent=1, ensure_ascii=False) + "\n")
    print(f"locked {PATH}")


if __name__ == "__main__":
    main()
