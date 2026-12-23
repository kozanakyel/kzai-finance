"""The texts of Pilot B: the live night asked again, with one thing we impose taken away.

The base is what the person really read that night: own wallet, diary, feed and memories. Only the
lookup tools are off, in every cell, because a batch call cannot answer them.

- no scorecard: "came_true", the "x of my last y calls came true" line and "you were right or wrong" go;
- optional: tomorrow may be answered "not_my_horizon", and the texts stop saying money is for tomorrow;
- true stop: a stop that already fired is shown as off. Only for people whose stop is silent.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache

from app.crowd.population import life_task
from app.people.decide_prompt import build_decide_user_prompt
from app.people.memory import memory_layers
from app.people.models import PersonMemory
from app.people.stack import LAYER_SEPARATOR, assemble_system_prompt

from exam import data, prompts, stops

OPT_OUT = "not_my_horizon"
SCORE_LINE = re.compile(r"Of my last \d+ calls for the next day, \d+ came true\.")


@dataclass(frozen=True)
class Cell:
    scorecard: bool = True
    optional: bool = False
    true_stop: bool = False


CELLS = {"today": Cell(), "nocard": Cell(scorecard=False), "optional": Cell(optional=True),
         "stop": Cell(true_stop=True)}
RUNS_PER_CELL = {"today": 2, "nocard": 2, "optional": 1, "stop": 2}

NO_SCORE = [("You\nwere right or wrong; you may keep your view, change it, or not know any more.",
             "You\nmay keep your view, change it, or not know any more.")]
OPTIONAL_TASK = [
    ("The day has just closed and tomorrow starts now.", "The day has just closed."),
    (("The question is not how today felt: it\nis what comes next. Look at today's news, prices and the people around you "
      "and ask how they\ncarry into tomorrow and the coming week."),
     "Look at today's news, prices and the people around you\nand ask what they mean over the stretch of time you care about."),
    ('"tomorrow": "up" | "down" | "flat" | "unsure",', f'"tomorrow": "up" | "down" | "flat" | "unsure" | "{OPT_OUT}",'),
    ('"unsure" means you honestly cannot call it.',
     ('"unsure" means you honestly cannot call it.\n  '
      f'For `tomorrow` only, "{OPT_OUT}" means one day is not a stretch this person looks at.')),
    ('"plan": "<what you mean to do tomorrow and on what,', '"plan": "<what you mean to do next and on what,'),
    ("- `plan` is optional: what you mean to do tomorrow.", "- `plan` is optional: what you mean to do next."),
]
OPTIONAL_COMMON = [
    ("Today is what you read; tomorrow is what your money\n   is for.",
     "Today is what you read; how far\n   ahead you look is up to the person you are."),
]


def swap(text: str, changes: list[tuple[str, str]]) -> str:
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"expected once, found {text.count(old)} times: {old[:60]!r}")
        text = text.replace(old, new)
    return text


def notes_before(code: str, night: str) -> tuple[list[str], list[str]]:
    """Weeks and months as the live run read them: everything that ended before the night."""
    last = date.fromisoformat(night) - timedelta(days=1)
    kept = [PersonMemory(persona_code=code, kind=row["kind"], text=row["text"],
                         period_start=date.fromisoformat(row["period_start"]),
                         period_end=date.fromisoformat(row["period_end"]),
                         created_at=datetime.fromisoformat(row["created_at"]))
            for row in data.memories().get(code, []) if date.fromisoformat(row["period_end"]) <= last]
    return memory_layers(kept)


def system_prompt(night: str, code: str, cell: Cell) -> str:
    texts = prompts.stack()
    home = texts.homes[code]
    if not texts.life_written(code):
        raise ValueError(f"{code} has no written life")
    task, common = life_task(texts.task), texts.common
    if not cell.scorecard:
        task = swap(task, NO_SCORE)
    if cell.optional:
        task, common = swap(task, OPTIONAL_TASK), swap(common, OPTIONAL_COMMON)
    weeks, months = notes_before(code, night)
    return assemble_system_prompt(common, "", "", "", None, home.voice, task, life=home.life_story,
                                  facts=home.life_facts, memories=home.memories, weeks=weeks or None,
                                  months=months or None)


def user_prompt(shown: dict, cell: Cell) -> str:
    day = copy.deepcopy(shown)
    day["me"]["tools"] = None
    if not cell.scorecard:
        if day.get("my_last_outlook"):
            day["my_last_outlook"].pop("came_true", None)
        if day.get("my_experience"):
            day["my_experience"] = [line for line in day["my_experience"] if not SCORE_LINE.fullmatch(line)] or None
    if cell.true_stop:
        stop = day["my_standing_orders"]["stop"]
        stop["status"] = (f"off: it already fired and sells nothing now; it switches on again once my unrealized "
                          f"P&L is back above {stop['at_pnl_pct']}%")
    return build_decide_user_prompt(day)


def request(night: str, code: str, cell: Cell) -> dict:
    """As the live crowd sends it; the system text is cut before the task so the person's part is cached once."""
    text = system_prompt(night, code, cell)
    cut = text.rindex(LAYER_SEPARATOR)
    return {**prompts.REQUEST,
            "system": [{"type": "text", "text": text[:cut], "cache_control": {"type": "ephemeral"}},
                       {"type": "text", "text": text[cut:]}],
            "messages": [{"role": "user", "content": user_prompt(data.shown_prompts()[(code, night)], cell)}]}


@lru_cache(maxsize=1)
def asked() -> dict[str, list[str]]:
    """Night -> the people who were asked that night in the live run."""
    nights: dict[str, list[str]] = {}
    for code, night in sorted(data.shown_prompts()):
        nights.setdefault(night, []).append(code)
    return nights


@lru_cache(maxsize=1)
def silent_stops() -> dict[str, list[str]]:
    """Night -> the coin holders who were shown a stop that had already fired."""
    rows = stops.joined(data.person_nights(), data.shown_prompts())
    rows = rows[rows.holds & rows.shown & rows.silent]
    nights: dict[str, list[str]] = {}
    for code, night in sorted(zip(rows.persona_code, rows.night.dt.strftime("%Y-%m-%d"))):
        nights.setdefault(night, []).append(code)
    return nights
