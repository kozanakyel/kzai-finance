"""Prompts, skills and model settings are files in the repo, never rows in a database.

    agents/<name>/instructions.md    an agent's own instructions (agents/desks/<desk>/ for a desk)
    agents/<name>/agent.yaml         what the agent is made of (app/agents/spec.py)
    skills/<name>/SKILL.md           a skill: front matter (name, description) and a body
    config/models.yaml               which model each role runs on

``prompt_version`` is a hash over all of them; each run stores it, so a piece of writing can always
be traced to the exact text and settings it was written with.
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache

from app.config.settings import REPO_ROOT

_FRONT_MATTER = re.compile(r"\A---\s*\n([\s\S]*?)\n---\s*\n?")


@lru_cache
def read_text(relative: str) -> str:
    """A file under the Kirke folder, as text."""
    return (REPO_ROOT / relative).read_text(encoding="utf-8")


def skill_text(name: str) -> str:
    """A skill's body, without its front matter."""
    return _FRONT_MATTER.sub("", read_text(f"skills/{name}/SKILL.md")).strip()


def skill_meta(name: str) -> dict[str, str]:
    """The ``key: value`` lines of a skill's front matter (name, description)."""
    match = _FRONT_MATTER.match(read_text(f"skills/{name}/SKILL.md"))
    meta: dict[str, str] = {}
    for line in (match.group(1).splitlines() if match else []):
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip().strip('"')
    return meta


def with_skills(text: str, skills: list[str] | tuple[str, ...]) -> str:
    """Instructions followed by whole skills, each under its own heading."""
    return "\n\n".join([text.strip(), *[f"# The {name} skill\n\n{skill_text(name)}" for name in skills]])


@lru_cache
def prompt_version() -> str:
    digest = hashlib.sha256()
    paths = [*(p for p in REPO_ROOT.glob("agents/**/*.md") if p.name != "README.md"), *REPO_ROOT.glob("agents/**/agent.yaml"),
             *REPO_ROOT.glob("skills/*/SKILL.md"), REPO_ROOT / "config" / "models.yaml"]
    for path in sorted(paths):
        digest.update(path.relative_to(REPO_ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return "p-" + digest.hexdigest()[:12]
