"""Prompts and skills are files in the repo, never rows in a database.

``prompts/*.md`` and ``prompts/desks/*.md`` hold the agents' instructions; ``skills/*/SKILL.md`` the
skills the main agent loads on demand. ``prompt_version`` is a hash over all of them; each run
stores it, so a piece of writing can always be traced to the exact text it was written with.
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache

from app.config.settings import REPO_ROOT

_FRONT_MATTER = re.compile(r"\A---\s*\n([\s\S]*?)\n---\s*\n?")


@lru_cache
def _read(relative: str) -> str:
    return (REPO_ROOT / relative).read_text(encoding="utf-8")


def prompt(name: str) -> str:
    """``prompts/{name}.md``; ``name`` may hold a folder, e.g. ``desks/crowd``."""
    return _read(f"prompts/{name}.md").strip()


def skill_text(name: str) -> str:
    """A skill's body, without its front matter."""
    return _FRONT_MATTER.sub("", _read(f"skills/{name}/SKILL.md")).strip()


def skill_meta(name: str) -> dict[str, str]:
    """The ``key: value`` lines of a skill's front matter (name, description)."""
    match = _FRONT_MATTER.match(_read(f"skills/{name}/SKILL.md"))
    meta: dict[str, str] = {}
    for line in (match.group(1).splitlines() if match else []):
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip().strip('"')
    return meta


@lru_cache
def prompt_version() -> str:
    digest = hashlib.sha256()
    for path in sorted([*REPO_ROOT.glob("prompts/**/*.md"), *REPO_ROOT.glob("skills/*/SKILL.md")]):
        digest.update(path.relative_to(REPO_ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return "p-" + digest.hexdigest()[:12]
