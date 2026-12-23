"""The texts of Pilot D: Pilot A with the life kept and the ready-made trading role taken out.

Three things go: the sentences in `texts/habits.json`, the one-line label under `me.backstory` ("sells on
every red candle"), and the names that give a role away (PANIC-01 becomes P-31, fomo-chat becomes the-chat).
Wallet, paper, diary and task are those of Pilot A.
"""
from __future__ import annotations

import json
import re
from functools import cache, lru_cache

from exam import habits, prompts

ROOMS = {"fomo-chat": "the-chat", "cautious-circle": "the-circle"}


@lru_cache(maxsize=1)
def marked() -> dict[str, set[str]]:
    return {code: set(found) for code, found in json.loads(habits.PATH.read_text())["people"].items()}


@lru_cache(maxsize=1)
def names() -> dict[str, str]:
    return {code: f"P-{i:02d}" for i, code in enumerate(prompts.codes(), 1)}


def plain_names(text: str) -> str:
    for old, new in {**names(), **ROOMS}.items():
        text = re.sub(re.escape(old), new, text, flags=re.IGNORECASE)
    return text


@cache
def system_prompt(code: str) -> str:
    parts = prompts.system_prompt(code).split(habits.BREAK)
    kept = "".join(piece for piece in habits.pieces(code) if piece.strip() not in marked()[code])
    return habits.BREAK.join([parts[0], plain_names(kept), parts[-1]])


def user_prompt(night: str, code: str) -> str:
    shown = json.loads(prompts.user_prompt(night, code))
    shown["me"] |= {"code": names()[code], "backstory": None}
    return json.dumps(shown, ensure_ascii=False)


def request(night: str, code: str) -> dict:
    return {**prompts.REQUEST,
            "system": [{"type": "text", "text": system_prompt(code), "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user_prompt(night, code)}]}
