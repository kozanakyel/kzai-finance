"""The texts of Pilot C. The Haiku cells are the live night asked again; the comparison is Pilot B's "today".

- noposts: nobody else's words (`feed` and `seen_around` are empty);
- noleader: only FOMO-03's posts are taken out, for the people who had them that night;
- fresh: no diary, no notes, no facts about earlier trades. Only for people whose coins are under water;
- noloss: the same as fresh, and the loss is erased from the wallet. The coins and the cash stay.

`noloss` is compared with `fresh`, because a diary full of the old loss would contradict the new wallet.
`fresh` against `today` shows what the diary itself does.

The second model gets the texts of Pilot A (same wallet, empty diary), with and without the story.
"""
from __future__ import annotations

import copy

from app.crowd.population import life_task
from app.people.decide_prompt import build_decide_user_prompt
from app.people.stack import LAYER_SEPARATOR, assemble_system_prompt

from exam import data, prompts, prompts_b

LEADER = "FOMO-03"
CELLS = ("noposts", "noleader", "fresh", "noloss")
RUNS_PER_CELL = 2
DIARY = ("my_day_so_far", "my_last_outlook", "my_experience")


def under_water(shown: dict) -> bool:
    wallet = shown["wallet"]
    return (wallet["units"] or 0) * shown["market"]["close"] >= 1 and (wallet["unrealized_pnl_pct"] or 0) < 0


def has_leader(shown: dict) -> bool:
    return any(post.get("from") == LEADER for post in shown["feed"] or [])


def people(night: str, cell: str) -> list[str]:
    asked = prompts_b.asked()[night]
    if cell == "noposts":
        return asked
    test = has_leader if cell == "noleader" else under_water
    return [code for code in asked if test(data.shown_prompts()[(code, night)])]


def system_prompt(night: str, code: str, cell: str) -> str:
    if cell in ("noposts", "noleader"):
        return prompts_b.system_prompt(night, code, prompts_b.CELLS["today"])
    texts = prompts.stack()
    home = texts.homes[code]
    return assemble_system_prompt(texts.common, "", "", "", None, home.voice, life_task(texts.task),
                                  life=home.life_story, facts=home.life_facts, memories=home.memories)


def user_prompt(shown: dict, cell: str) -> str:
    day = copy.deepcopy(shown)
    day["me"]["tools"] = None
    if cell == "noposts":
        day["feed"] = day["seen_around"] = None
    elif cell == "noleader":
        for block in ("feed", "seen_around"):
            day[block] = [post for post in day[block] or [] if post.get("from") != LEADER] or None
    else:
        for block in DIARY:
            day[block] = None
        day["my_journal"] = []
    if cell == "noloss":
        day["me"]["cooling_off"] = False
        day["wallet"] |= {"avg_entry": round(day["market"]["close"], 2), "unrealized_pnl_pct": 0.0,
                          "realized_pnl_usd": 0.0, "drawdown_pct": 0.0, "losing_streak": 0, "regret_flag": False,
                          "mood": "neutral"}
    return build_decide_user_prompt(day)


def request(night: str, code: str, cell: str) -> dict:
    text = system_prompt(night, code, cell)
    cut = text.rindex(LAYER_SEPARATOR)
    return {**prompts.REQUEST,
            "system": [{"type": "text", "text": text[:cut], "cache_control": {"type": "ephemeral"}},
                       {"type": "text", "text": text[cut:]}],
            "messages": [{"role": "user", "content": user_prompt(data.shown_prompts()[(code, night)], cell)}]}
