"""The texts of Pilot A: one wallet, one paper, empty diary, with and without a life story.

The system prompt comes from the live code and the live person folders (`kzai/app`), without the
memories a person gathered inside the crowd. Everything a person carries over from earlier nights
is empty in both conditions, so the story is the only difference between them. Without a story all
38 prompts of a night are the same text.
"""
from __future__ import annotations

import json
import sys
from functools import cache, lru_cache
from statistics import median
from types import SimpleNamespace

from exam import data

KZAI = data.ROOT.parent.parent / "kzai"
if str(KZAI) not in sys.path:
    sys.path.insert(0, str(KZAI))

from app.crowd.population import JudgementStack, life_task
from app.people.decide_prompt import build_decide_user_prompt
from app.people.stack import assemble_system_prompt

BLANK = "PERSON"
CASH_USD = COINS_USD = 50_000.0
REQUEST = {"model": "claude-haiku-5-5", "max_tokens": 20_000, "output_config": {"effort": "medium"}}  # as live


@lru_cache(maxsize=1)
def stack() -> JudgementStack:
    return JudgementStack(data.POPULATION)


def codes() -> list[str]:
    return sorted(stack().homes)


def system_prompt(code: str | None) -> str:
    texts = stack()
    if code is None:
        return assemble_system_prompt(texts.common, "", "", "", task=life_task(texts.task))
    if not texts.life_written(code):
        raise ValueError(f"{code} has no written life")
    return texts.system_prompt(SimpleNamespace(persona_code=code))


@lru_cache(maxsize=1)
def shared_sizes() -> dict:
    """One size table for everyone: the median of the 38 tables."""
    tables = [home.spec.model_dump()["sizes"] for home in stack().homes.values()]
    return {side: {size: float(median(t[side][size] for t in tables)) for size in ("light", "normal", "heavy")}
            for side in ("buy", "sell")}


@cache
def night_facts(night: str) -> dict:
    """Market, sentiment and the full paper of a night, from the prompts stored that night.

    People read some sections in full and some as headlines; the longest version is the full one."""
    prompts = [p for (_, date), p in sorted(data.shown_prompts().items()) if date == night]
    if not prompts:
        raise ValueError(f"no stored prompts for {night}")
    shared = {json.dumps([p["asset"], p["market"], p["sentiment"]], sort_keys=True) for p in prompts}
    if len(shared) != 1:
        raise ValueError(f"people saw different markets on {night}")
    pages: dict[str, str] = {}
    for prompt in prompts:
        for section, text in (prompt["my_pages"] or {}).items():
            if len(text) > len(pages.get(section, "")):
                pages[section] = text
    first = prompts[0]
    return {"asset": first["asset"], "market": first["market"], "sentiment": first["sentiment"],
            "my_pages": dict(sorted(pages.items()))}


def user_prompt(night: str, code: str | None) -> str:
    facts = night_facts(night)
    close = facts["market"]["close"]
    backstory = stack().homes[code].spec.backstory if code else None
    return build_decide_user_prompt({
        **facts,
        "me": {"code": code or BLANK, "backstory": backstory, "leverage": 1.0, "cooling_off": False, "bored": False,
               "sizes": shared_sizes(), "friends": {}, "follows": [], "tools": None},
        "wallet": {"cash_usd": CASH_USD, "units": round(COINS_USD / close, 6), "avg_entry": close,
                   "unrealized_pnl_pct": 0.0, "realized_pnl_usd": 0.0, "equity_usd": CASH_USD + COINS_USD,
                   "drawdown_pct": 0.0, "days_in_position": 0, "losing_streak": 0, "regret_flag": False,
                   "mood": "neutral"},
        "my_journal": [],
    })


def request(night: str, code: str | None) -> dict:
    """The body of one Messages call, as the live crowd sends it, without tools."""
    return {**REQUEST,
            "system": [{"type": "text", "text": system_prompt(code), "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user_prompt(night, code)}]}
