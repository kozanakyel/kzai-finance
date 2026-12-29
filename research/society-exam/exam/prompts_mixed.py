"""The texts of the mixed-profile pilot (Shortcut #114): one person, ten money moments, four mixes.

`texts/mixed_profiles.json` holds twelve shortened lives without any trading past. Ten dated moments with money are
added as memories; each exists twice, careful and chasing. The mix is how many of the ten are the chasing ones: 0, 3, 7
or 10. No type name, no percentage and no rule is written anywhere. Rules and task are the live texts of version `020`;
wallet, sizes and the empty diary are those of Pilot A.
"""
from __future__ import annotations

import json
from functools import cache, lru_cache

import exam
from exam import data, prompts

from app.crowd.population import life_task
from app.people.stack import assemble_system_prompt

PATH = data.ROOT / "texts" / "mixed_profiles.json"
MIXES = ("careful", "mostly_careful", "mostly_chasing", "chasing")        # 0, 3, 7 and 10 chasing moments


@lru_cache(maxsize=1)
def people() -> dict[str, dict]:
    return json.loads(PATH.read_text())["people"]


def chasing_places(person: dict, mix: str) -> set[int]:
    return {"careful": set(), "mostly_careful": set(person["chasing_in_70_30"]),
            "mostly_chasing": set(range(10)) - set(person["careful_in_30_70"]), "chasing": set(range(10))}[mix]


def moments(code: str, mix: str) -> list[str]:
    person = people()[code]
    turned = chasing_places(person, mix)
    return [f"{m['when']} {m['chasing' if i in turned else 'careful']}" for i, m in enumerate(person["moments"])]


@lru_cache(maxsize=1)
def live() -> exam.LiveStack:
    return exam.LiveStack(data.POPULATION)


@cache
def system_prompt(code: str, mix: str) -> str:
    person = people()[code]
    return assemble_system_prompt(live().common, "", "", "", task=life_task(live().task), life=person["life"],
                                  facts=person["facts"], memories=moments(code, mix))


def user_prompt(facts: dict, code: str) -> str:
    """`facts` is one night: asset, market, sentiment and the full paper. The same text for all four mixes."""
    close = facts["market"]["close"]
    return prompts.build_decide_user_prompt({
        **facts,
        "me": {"code": code, "backstory": people()[code]["line"], "cooling_off": False, "bored": False,
               "sizes": prompts.shared_sizes(), "friends": {}, "follows": [], "tools": None},
        "wallet": {"cash_usd": prompts.CASH_USD, "units": round(prompts.COINS_USD / close, 6), "avg_entry": close,
                   "unrealized_pnl_pct": 0.0, "realized_pnl_usd": 0.0, "equity_usd": prompts.CASH_USD + prompts.COINS_USD,
                   "drawdown_pct": 0.0, "days_in_position": 0, "losing_streak": 0, "regret_flag": False, "mood": "neutral"},
        "my_journal": [],
    })


def request(facts: dict, code: str, mix: str) -> dict:
    return {**prompts.REQUEST,
            "system": [{"type": "text", "text": system_prompt(code, mix), "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user_prompt(facts, code)}]}
