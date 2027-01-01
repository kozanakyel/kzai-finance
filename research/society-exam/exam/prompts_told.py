"""The texts of Shortcut #131, step 1: the same ten money moments, told as a feeling only or as a trade only.

The lives, the facts and the 7/3 and 3/7 places are those of the mixed-profile pilot (#114). Its moments told both what a
person felt and what they did; that text is kept as `both` and is asked again once, to see whether the model still answers as
it did. In `feeling` the moment stops before the decision. In `trade` a plain scene, the same for both sides, is followed by
"I bought some." or "I bought nothing.". One closing sentence says that the other half is not written down. No profit, loss,
type name or percentage is told anywhere. The texts are private: they stay in the project folder, the lock holds their hash.
"""
from __future__ import annotations

import json
from functools import cache, lru_cache
from pathlib import Path

import exam
from exam import data, prompts

from app.crowd.population import life_task
from app.people.stack import assemble_system_prompt

KINDS = ("feeling", "trade")
MIXES = ("careful", "mostly_careful", "mostly_chasing", "chasing")        # 0, 3, 7 and 10 chasing moments
NOT_TOLD = {"feeling": " I have not written down here what I did on those days.",
            "trade": " I have not written down here what I felt on those days.", "both": ""}


@lru_cache(maxsize=4)
def people(folder: Path) -> dict[str, dict]:
    return json.loads((folder / "texts.json").read_text())["people"]


def chasing_places(person: dict, mix: str) -> set[int]:
    return {"careful": set(), "mostly_careful": set(person["chasing_in_70_30"]),
            "mostly_chasing": set(range(10)) - set(person["careful_in_30_70"]), "chasing": set(range(10))}[mix]


def moments(person: dict, kind: str, mix: str) -> list[str]:
    turned = chasing_places(person, mix)
    return [f"{m['when']} {m[kind]['chasing' if i in turned else 'careful']}" for i, m in enumerate(person["moments"])]


@lru_cache(maxsize=1)
def live() -> exam.LiveStack:
    return exam.LiveStack(data.POPULATION)


@cache
def system_prompt(folder: Path, code: str, kind: str, mix: str) -> str:
    person = people(folder)[code]
    return assemble_system_prompt(live().common, "", "", "", task=life_task(live().task), life=person["life"],
                                  facts=person["facts"] + NOT_TOLD[kind], memories=moments(person, kind, mix))


def user_prompt(facts: dict, code: str, line: str) -> str:
    """`facts` is one night: asset, market, sentiment and the full paper. The same text in every version."""
    close = facts["market"]["close"]
    return prompts.build_decide_user_prompt({
        **facts,
        "me": {"code": code, "backstory": line, "cooling_off": False, "bored": False,
               "sizes": prompts.shared_sizes(), "friends": {}, "follows": [], "tools": None},
        "wallet": {"cash_usd": prompts.CASH_USD, "units": round(prompts.COINS_USD / close, 6), "avg_entry": close,
                   "unrealized_pnl_pct": 0.0, "realized_pnl_usd": 0.0, "equity_usd": prompts.CASH_USD + prompts.COINS_USD,
                   "drawdown_pct": 0.0, "days_in_position": 0, "losing_streak": 0, "regret_flag": False, "mood": "neutral"},
        "my_journal": [],
    })


def request(folder: Path, facts: dict, code: str, kind: str, mix: str) -> dict:
    return {**prompts.REQUEST,
            "system": [{"type": "text", "text": system_prompt(folder, code, kind, mix), "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user_prompt(facts, code, people(folder)[code]["line"])}]}
