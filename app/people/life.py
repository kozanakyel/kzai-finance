"""A person's life: the facts code can use and the story a reviewer reads. Pure.

Two files sit beside ``persona.yaml`` once a life is written, and both enter the person's
prompt every day in full; there is no short version:

* ``story.md``    the life in their own words: where they come from, what money means to them,
                  how they have actually traded, year by year, and how they break their own rules.
* ``life.yaml``   the facts of that life: age, work, household, money pressures, the crypto history
                  with years, what they read and watch, how they are online, a day plan, habits and
                  the memories that stay with them.

Nothing here moves money. ``check_story`` is the reviewer's first pass: it returns the problems
it can see, and an empty list means the draft is ready for a person to read.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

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
    memories: list[Memory] = Field(min_length=3)


class StoryDraft(BaseModel):
    life: LifeFacts
    story: str = Field(min_length=1)


def prompt_memories(life: LifeFacts, n: int | None = None) -> list[str]:
    """The memories that enter the prompt, oldest first: all of them unless ``n`` caps them
    to the strongest (newer first among equals)."""
    picked = sorted(life.memories, key=lambda m: (-m.salience, -m.year))[:n] if n else list(life.memories)
    return [f"{m.year}: {m.text.strip()}" for m in sorted(picked, key=lambda m: m.year)]


ROLE_WORDS = {
    "broadcaster": "I post to a wide audience, and people copy what I post.",
    "coach": "A few people follow me closely, and I advise them in private.",
    "regular": "I read my feeds and post now and then.",
    "lurker": "I read everything and almost never post.",
    "offline": "I am not on social media; news reaches me late, through people I know.",
}


def life_facts_text(life: LifeFacts) -> str:
    """Every fact in ``life.yaml`` except the memories, as plain lines for the prompt."""
    lines = [
        f"Age {life.age}, {life.gender}. {life.place} ({life.timezone}).",
        f"Work: {life.job}. Education: {life.education}.",
        f"Household: {life.household}.",
    ]
    if life.money_pressures:
        lines.append("Money pressures: " + "; ".join(life.money_pressures) + ".")
    lines.append("My crypto history:")
    lines += [f"- {e.year}: {e.event.strip()} Outcome: {e.outcome.strip()}"
              for e in sorted(life.crypto_history, key=lambda e: e.year)]
    lines.append("What I read, watch and hear:")
    lines += [f"- {m.source} ({m.kind}, {m.how_often})" for m in life.media_diet]
    lines.append("Online: " + ROLE_WORDS[life.social_role])
    lines.append("My day:")
    lines += [f"- {s.start}-{s.end} {s.what}" + (" (I check the market)" if s.checks_market else "")
              for s in life.day_plan]
    if life.habits:
        lines.append("Habits: " + "; ".join(life.habits) + ".")
    return "\n".join(lines)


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
    """What a reviewer would bounce before reading: an empty story, a contradicted age, an unknown
    person, a friend the story forgot. No length limit: the story is as long as the life needs. Returns readable problems; empty means ready to read."""
    problems: list[str] = []
    if not draft.story.strip():
        problems.append("the story is empty")
    age = re.match(r"\s*(\d{2})\b", backstory or "")
    if age and int(age.group(1)) != draft.life.age:
        problems.append(f"age {draft.life.age} contradicts the backstory's {age.group(1)}")
    if population_codes is not None:
        unknown = sorted({c for c in CODE.findall(draft.story) if c not in population_codes})
        if unknown:
            problems.append(f"names people who are not in the crowd: {', '.join(unknown)}")
    for friend in sorted(friends or {}):
        if friend not in draft.story:
            problems.append(f"friend {friend} from persona.yaml is missing from the story")
    if code in CODE.findall(draft.story):
        problems.append("the story names its own code; write it in the first person")
    return problems


__all__ = [
    "ROLE_WORDS",
    "SOCIAL_ROLES",
    "CryptoEvent",
    "DaySlot",
    "LifeFacts",
    "MediaSource",
    "Memory",
    "StoryDraft",
    "check_story",
    "n_words",
    "life_facts_text",
    "prompt_memories",
]
