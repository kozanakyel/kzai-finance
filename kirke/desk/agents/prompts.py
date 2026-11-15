"""Prompts are files in the repo, never rows in a database.

``prompts/*.md`` hold the small agents' instructions and ``skills/*/SKILL.md`` the two skills.
``prompt_version`` is a hash over all of them and the template limits; each report row stores
it, so a report can always be traced to the exact text it was written with.
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache

from desk.config.settings import REPO_ROOT
from desk.report.limits import limits_for_prompt

PROMPT_FILES = ("prompts/classifier.md", "prompts/researcher.md", "prompts/crowd-analyst.md",
                "skills/report/SKILL.md", "skills/kzai/SKILL.md")


@lru_cache
def _read(relative: str) -> str:
    return (REPO_ROOT / relative).read_text(encoding="utf-8")


def prompt(name: str) -> str:
    return _read(f"prompts/{name}.md").strip()


def skill(name: str) -> str:
    """A skill's body, without its front matter."""
    return re.sub(r"\A---[\s\S]*?---\s*", "", _read(f"skills/{name}/SKILL.md")).strip()


def kirke_instructions() -> str:
    """The main agent's instructions: the report skill, the kzai skill and the template limits."""
    return "\n\n".join([skill("report"), "# The kzai skill\n\n" + skill("kzai"),
                        "# Template limits\n\nThe validator rejects a draft that breaks any of these.\n\n" + limits_for_prompt()])


def crowd_analyst_instructions() -> str:
    return prompt("crowd-analyst") + "\n\n# The kzai skill\n\n" + skill("kzai")


@lru_cache
def prompt_version() -> str:
    digest = hashlib.sha256()
    for relative in PROMPT_FILES:
        digest.update(relative.encode())
        digest.update(_read(relative).encode("utf-8"))
    digest.update(limits_for_prompt().encode("utf-8"))
    return "p-" + digest.hexdigest()[:12]
