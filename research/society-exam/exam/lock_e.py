"""Lock Pilot E before its first answer: python -m exam.lock_e  ->  locks/pilot_e.json, once."""
from __future__ import annotations

import hashlib
import json

from exam import data, prompts, prompts_e, settings

PATH = data.ROOT / "locks" / "pilot_e.json"
JUDGES = ("exam/pilot_e.py", "exam/within_groups.py", "exam/score.py", "exam/score_c.py", "exam/noise.py", "exam/prompts_e.py",
          "exam/prompts.py", "texts/edits.json")
NIGHT_ESTIMATE = 0.14       # dollars; 76 calls a night, as Pilot D


def content() -> dict:
    nights = settings.check()["pilot_nights"]
    return {
        "question": "Do the people stay themselves when only the chosen ready-made orders leave their text?",
        "pilot_nights": nights,
        "people": prompts.codes(),
        "edited": sorted(prompts_e.edits()),
        "runs": ["edit1", "edit2"],
        "changed": "texts/edits.json: sentences that say which trade follows when something happens, and five half labels",
        "compared_with": "Pilot A's story and blank runs: same nights, wallet, paper, empty diary",
        "judged_on": "BUY, HOLD or SELL",
        "judged": {
            "within_groups": "two people of one group against one person asked twice, all 38, after the edit",
            "story_after_edit": "the edited lives against no life, the 16 edited people, beyond repeat noise",
            "self_rise": "how much more often an edited person contradicts themselves than with the full life",
            "edit_effect": "full life against edited life, the 16 edited people, beyond repeat noise",
            "nothing_changed": "the same comparison for the 22 people whose text is untouched; a check on the method",
        },
        "rule": {"seen": "the whole 95% t interval over nights is above 0", "not_seen": "anything else; the interval is printed"},
        "reading": {
            "the list stands": "within_groups and story_after_edit seen, self_rise not seen",
            "talk about the list again": "within_groups or story_after_edit not seen, or self_rise seen",
            "no reading": "nothing_changed seen: the model or the method moved, not the text",
        },
        "expected_and_not_a_fault": "panic sellers sell less, FOMO traders buy less",
        "reported_without_rule": ["the same numbers for tomorrow's answer", "actions per archetype", "actions per person"],
        "missing": "more than 5% missing in one run stops the pilot",
        "spending_stop_usd": 2.0,
        "request": prompts.REQUEST,
        "judges": {name: hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() for name in JUDGES},
        "prompts": {night: {code: settings.digest(prompts_e.request(night, code)) for code in prompts.codes()} for night in nights},
    }


def check() -> dict:
    locked = json.loads(PATH.read_text())
    now = json.loads(json.dumps(content()))
    changed = [key for key in now if now[key] != locked.get(key)]
    if changed:
        raise ValueError(f"no longer what was locked: {', '.join(changed)}")
    return locked


def requests_for(night: str, locked: dict) -> list[dict]:
    return [{"custom_id": f"{night}_{code}_{run}", "params": prompts_e.request(night, code)}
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
