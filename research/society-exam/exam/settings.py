"""The settings of Pilot A: python -m exam.settings  ->  settings/pilot_a.json.

The file holds the nights, the people, the request settings and a SHA-256 of every prompt.
`check()` fails when the code no longer matches it.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from exam import data, prompts

PATH = data.ROOT / "settings" / "pilot_a.json"
SEED = 20261223
NIGHT_ESTIMATE = 0.30       # dollars, from counted prompt tokens and the live answer length


def requests_for(night: str, stored: dict) -> list[dict]:
    from exam import batch
    return batch.requests_for(night, stored["people"])


def choose_nights(moves: pd.Series, seed: int = SEED) -> tuple[list[str], list[str]]:
    """Sort the 30 nights by the day's price move, cut into 10 groups of three, draw one from each.

    So falls, quiet days and rises are in the pilot, and the 20 others keep the same mix."""
    if len(moves) != 30:
        raise ValueError(f"expected 30 nights, got {len(moves)}")
    rng = np.random.default_rng(seed)
    ordered = moves.sort_values(kind="stable").index.to_numpy().reshape(10, 3)
    pilot = sorted(row[rng.integers(3)] for row in ordered)
    return pilot, sorted(set(moves.index) - set(pilot))


def stored_moves() -> pd.Series:
    nights = {date for _, date in data.shown_prompts()}
    moves = data.runs().set_index("night").move_pct
    moves.index = moves.index.strftime("%Y-%m-%d")
    return moves[moves.index.isin(nights)]


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def content() -> dict:
    pilot, unused = choose_nights(stored_moves())
    people = prompts.codes()
    return {
        "question": "Does a life story change the answer for tomorrow, and does it set the 38 people apart?",
        "runs_per_night": ["story", "story again", "no story", "no story again"],
        "people": people,
        "pilot_nights": pilot,
        "unused_nights": unused,
        "outcome": "outlook.tomorrow: up, down, flat or unsure",
        "measured": {
            "story_effect": "how much more often answers differ with and without the story than between two runs",
            "people_apart": "how much more often two people differ, both with their story, than one person from themselves",
            "interval": "95% t interval over nights",
        },
        "missing": "a failed or expired request is sent once more; an answer without a valid outlook stays missing; "
                   "more than 5% missing in one run stops the pilot",
        "also_reported": ["share saying down, per run", "action", "chance_up_this_week"],
        "spending_stop_usd": 3.5,
        "request": prompts.REQUEST,
        "prompts": {night: {code or prompts.BLANK: digest(prompts.request(night, code)) for code in [None, *people]}
                    for night in pilot + unused},
    }


def check() -> dict:
    stored = json.loads(PATH.read_text())
    now = json.loads(json.dumps(content()))
    changed = [key for key in now if now[key] != stored.get(key)]
    if changed:
        raise ValueError(f"no longer matches the settings: {', '.join(changed)}")
    return stored


def main() -> None:
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text(json.dumps(content(), indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {PATH}")


if __name__ == "__main__":
    main()
