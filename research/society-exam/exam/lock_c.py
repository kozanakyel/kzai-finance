"""Lock Pilot C before its first answer is read: python -m exam.lock_c  ->  locks/pilot_c.json, once.

Only four length and cost checks of the second model came first (`exam.deepseek size`); they chose the
thinking effort and the number of nights that fit the owner's cap.
"""
from __future__ import annotations

import hashlib
import json

from exam import data, deepseek, lock_b, prompts, prompts_c, score_c, settings

PATH = data.ROOT / "locks" / "pilot_c.json"
JUDGES = ("exam/score_c.py", "exam/score.py", "exam/noise.py", "exam/prompts_c.py", "exam/prompts_b.py", "exam/prompts.py")
NIGHT_ESTIMATE = 0.27       # dollars; about 188 calls a night at the price of Pilot B
EFFORT = "low"
SPREAD = (0, 2, 4, 5, 7, 9)     # places in the ten nights sorted by the day's move: falls, quiet days and rises


def second_model_nights(nights: list[str]) -> list[str]:
    ordered = settings.stored_moves()[nights].sort_values(kind="stable").index
    return sorted(ordered[i] for i in SPREAD)


def content() -> dict:
    nights = settings.check()["pilot_nights"]
    small = second_model_nights(nights)
    return {
        "question": "Do the person's loss, other people's posts or the model behind them drive what they do?",
        "pilot_nights": nights,
        "runs_per_cell": prompts_c.RUNS_PER_CELL,
        "people": {night: {cell: prompts_c.people(night, cell) for cell in prompts_c.CELLS} for night in nights},
        "compared_with": "Pilot B's two runs of today's setup, same nights, same day of asking",
        "judged_on": "BUY, HOLD or SELL",
        "judged": {name: f"{one} against {two}" for name, (one, two) in score_c.PAIRS.items()},
        "rule": {"seen": "the whole 95% t interval over nights is above 0", "not_seen": "anything else; the interval is printed"},
        "reported_without_rule": ["the same four numbers for tomorrow's answer", "change in the share of each action and answer",
                                  "the second model's own story effect and spread between people", "actions per archetype"],
        "missing": "a failed request is sent once more; more than 5% missing in one run stops the pilot",
        "spending_stop_usd": 3.5,
        "request": prompts.REQUEST,
        "second_model": {
            "model": deepseek.MODEL, "effort": EFFORT, "nights": small, "people": prompts.codes(),
            "texts": "Pilot A: same wallet, empty diary; with the story twice, without it "
                     f"{deepseek.BLANKS} times a night",
            "judged": "carries: agreement with Haiku on the same person's action minus on different people's",
            "why_fewer_nights": "the owner pays this model himself: hard cap $2.50, calls stop at $2.30, tests included",
        },
        "judges": {name: hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() for name in JUDGES},
        "prompts": {night: {cell: {code: settings.digest(prompts_c.request(night, code, cell))
                                   for code in prompts_c.people(night, cell)} for cell in prompts_c.CELLS} for night in nights},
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
    for cell, codes in locked["people"][night].items():
        for code in codes:
            params = prompts_c.request(night, code, cell)
            rows += [{"custom_id": f"{night}_{code}_{cell}{i}", "params": params}
                     for i in range(1, prompts_c.RUNS_PER_CELL + 1)]
    return rows


def main() -> None:
    if PATH.exists():
        check()
        print(f"already locked and unchanged: {PATH}")
        return
    lock_b.check()
    PATH.write_text(json.dumps(content(), indent=1, ensure_ascii=False) + "\n")
    print(f"locked {PATH}")


if __name__ == "__main__":
    main()
