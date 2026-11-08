"""A person's life: the facts code can use and the story a reviewer reads. Pure.

Three files sit beside ``persona.yaml`` once a story is written:

* ``life.yaml``   facts code can use: age, work, household, money pressures, the crypto history
                  with years, what they read and watch, their social role, a day plan, habits and
                  the few memories that stay with them.
* ``story.md``    the life in their own words, three to four pages, for a reviewer and for memory.
* ``summary.md``  the short version that will enter their prompt every day.

Nothing here moves money. ``check_story`` is the reviewer's first pass: it returns the problems
it can see, and an empty list means the draft is ready for a person to read.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

STORY_MIN_WORDS, STORY_MAX_WORDS = 1300, 2600
SUMMARY_MIN_WORDS, SUMMARY_MAX_WORDS = 150, 320
FIRST_CRYPTO_YEAR, LAST_YEAR = 2009, 2026

SocialRole = Literal["broadcaster", "coach", "regular", "lurker", "offline"]
SOCIAL_ROLES: tuple[str, ...] = ("broadcaster", "coach", "regular", "lurker", "offline")
MediaKind = Literal["feed", "chat", "video", "news", "podcast", "word_of_mouth", "none"]


class CryptoEvent(BaseModel):
    year: int = Field(ge=FIRST_CRYPTO_YEAR, le=LAST_YEAR)
    event: str
    outcome: str


class MediaSource(BaseModel):
    source: str
    kind: MediaKind
    how_often: str


class DaySlot(BaseModel):
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")
    what: str
    checks_market: bool = False


class Memory(BaseModel):
    year: int = Field(ge=1950, le=LAST_YEAR)
    text: str
    salience: int = Field(ge=1, le=5)


class LifeFacts(BaseModel):
    age: int = Field(ge=18, le=95)
    gender: str
    place: str
    timezone: str
    job: str
    education: str
    household: str
    money_pressures: list[str] = Field(default_factory=list)
    crypto_history: list[CryptoEvent] = Field(min_length=1)
    media_diet: list[MediaSource] = Field(min_length=1)
    social_role: SocialRole
    day_plan: list[DaySlot] = Field(min_length=2)
    habits: list[str] = Field(default_factory=list)
    memories: list[Memory] = Field(min_length=3, max_length=8)


class StoryDraft(BaseModel):
    life: LifeFacts
    story: str = Field(min_length=1)
    summary: str = Field(min_length=1)


PROMPT_MEMORIES = 3


def prompt_memories(life: LifeFacts, n: int = PROMPT_MEMORIES) -> list[str]:
    """The memories that enter every prompt: the strongest first, the newer first among equals."""
    ranked = sorted(life.memories, key=lambda m: (-m.salience, -m.year))
    return [f"{m.year}: {m.text.strip()}" for m in ranked[:n]]


def n_words(text: str) -> int:
    return len(text.split())


CODE = re.compile(r"\b[A-Z]{4,5}-\d{2}\b")


def check_story(
    draft: StoryDraft,
    code: str,
    backstory: str,
    friends: dict[str, str] | None = None,
    population_codes: set[str] | None = None,
) -> list[str]:
    """What a reviewer would bounce before reading: length, a contradicted age, an unknown
    person, a friend the story forgot. Returns readable problems; empty means ready to read."""
    problems: list[str] = []
    w, s = n_words(draft.story), n_words(draft.summary)
    if not STORY_MIN_WORDS <= w <= STORY_MAX_WORDS:
        problems.append(f"story has {w} words; expected {STORY_MIN_WORDS}-{STORY_MAX_WORDS}")
    if not SUMMARY_MIN_WORDS <= s <= SUMMARY_MAX_WORDS:
        problems.append(f"summary has {s} words; expected {SUMMARY_MIN_WORDS}-{SUMMARY_MAX_WORDS}")
    age = re.match(r"\s*(\d{2})\b", backstory or "")
    if age and int(age.group(1)) != draft.life.age:
        problems.append(f"age {draft.life.age} contradicts the backstory's {age.group(1)}")
    if population_codes is not None:
        unknown = sorted({c for c in CODE.findall(draft.story + " " + draft.summary) if c not in population_codes})
        if unknown:
            problems.append(f"names people who are not in the crowd: {', '.join(unknown)}")
    for friend in sorted(friends or {}):
        if friend not in draft.story:
            problems.append(f"friend {friend} from persona.yaml is missing from the story")
    if code in CODE.findall(draft.summary):
        problems.append("the summary names its own code; write it in the first person")
    return problems


__all__ = [
    "PROMPT_MEMORIES",
    "SOCIAL_ROLES",
    "STORY_MAX_WORDS",
    "STORY_MIN_WORDS",
    "SUMMARY_MAX_WORDS",
    "SUMMARY_MIN_WORDS",
    "CryptoEvent",
    "DaySlot",
    "LifeFacts",
    "MediaSource",
    "Memory",
    "StoryDraft",
    "check_story",
    "n_words",
    "prompt_memories",
]
