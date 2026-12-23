"""The texts of Pilot E: Pilot A with the chosen edit of the life, and nothing else.

`texts/edits.json` holds the edit word for word: 16 people lose the sentences that say which trade follows
when something happens, and five of them the half of their one-line label that says the same. The other 22
people get exactly the text of Pilot A, so their answers show how much moves when nothing was changed.
"""
from __future__ import annotations

import json
from functools import cache, lru_cache

from exam import data, prompts

PATH = data.ROOT / "texts" / "edits.json"


@lru_cache(maxsize=1)
def edits() -> dict[str, dict]:
    return json.loads(PATH.read_text())["people"]


@cache
def system_prompt(code: str) -> str:
    text = prompts.system_prompt(code)
    for change in edits().get(code, {}).get("changes", []):
        if text.count(change["before"]) != 1:
            raise ValueError(f"{code}: expected once, found {text.count(change['before'])} times: {change['before'][:60]!r}")
        text = text.replace(change["before"], change["after"])
    return text


def user_prompt(night: str, code: str) -> str:
    shown = json.loads(prompts.user_prompt(night, code))
    label = edits().get(code, {}).get("label")
    if label is None:
        return prompts.user_prompt(night, code)
    shown["me"]["backstory"] = label
    return json.dumps(shown, ensure_ascii=False)


def request(night: str, code: str) -> dict:
    return {**prompts.REQUEST,
            "system": [{"type": "text", "text": system_prompt(code), "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user_prompt(night, code)}]}
