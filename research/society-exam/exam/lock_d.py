"""Lock Pilot D before its first answer: python -m exam.lock_d  ->  locks/pilot_d.json, once."""
from __future__ import annotations

import hashlib
import json

from exam import data, prompts, prompts_d, settings

PATH = data.ROOT / "locks" / "pilot_d.json"
JUDGES = ("exam/pilot_d.py", "exam/score.py", "exam/score_c.py", "exam/noise.py", "exam/habits.py", "exam/prompts_d.py",
          "exam/prompts.py", "texts/habits.json")
NIGHT_ESTIMATE = 0.14       # dollars; 76 calls a night at the price of the story runs of Pilot A


def content() -> dict:
    nights = settings.check()["pilot_nights"]
    return {
        "question": "Is the behaviour a role we wrote down, or does it follow from the life?",
        "pilot_nights": nights,
        "people": prompts.codes(),
        "runs": ["life1", "life2"],
        "changed": "ready-made trading habits, the one-line label and the telling code names are taken out of the life",
        "compared_with": "Pilot A's story and blank runs: same nights, wallet, paper, empty diary",
        "judged_on": "BUY, HOLD or SELL",
        "judged": {
            "character": "life without habits against no life, beyond repeat noise",
            "role": "full life against life without habits, beyond repeat noise",
            "people_apart": "two people against one person asked twice, life without habits",
        },
        "rule": {"seen": "the whole 95% t interval over nights is above 0", "not_seen": "anything else; the interval is printed"},
        "reading": {"character and role seen": "both carry behaviour; the two sizes say how much",
                    "only character seen": "the life is enough", "only role seen": "the people were reading out a role"},
        "reported_without_rule": ["the same numbers for tomorrow's answer", "actions per archetype", "actions per person",
                                  "agreement of a person with their own full life"],
        "missing": "more than 5% missing in one run stops the pilot",
        "spending_stop_usd": 2.5,
        "request": prompts.REQUEST,
        "judges": {name: hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() for name in JUDGES},
        "prompts": {night: {code: settings.digest(prompts_d.request(night, code)) for code in prompts.codes()} for night in nights},
    }


def check() -> dict:
    locked = json.loads(PATH.read_text())
    now = json.loads(json.dumps(content()))
    changed = [key for key in now if now[key] != locked.get(key)]
    if changed:
        raise ValueError(f"no longer what was locked: {', '.join(changed)}")
    return locked


def requests_for(night: str, locked: dict) -> list[dict]:
    return [{"custom_id": f"{night}_{code}_{run}", "params": prompts_d.request(night, code)}
            for code in locked["people"] for run in locked["runs"]]


def main() -> None:
    if PATH.exists():
        check()
        print(f"already locked and unchanged: {PATH}")
        return
    PATH.write_text(json.dumps(content(), indent=1, ensure_ascii=False) + "\n")
    print(f"locked {PATH}")


if __name__ == "__main__":
    main()
