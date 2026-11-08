"""The population on disk: one folder per person. File reading only.

    app/people/personas/
    ├── _common.md                 shared rules for every person
    ├── _tasks/<task>.md           decide · talk · reflect · onboard
    ├── archetypes/<archetype>/    the archetype texts
    └── <population>/<CODE>/       persona.yaml · card.md · voice.md
                                   (+ life.yaml · story.md · summary.md once a life is written)

This module only reads files: which people exist, their card and voice, the shared rules
and the task texts. What a ``persona.yaml`` means and how a folder becomes a ``personas``
row is ``app/crowd/population.py``.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

PERSONAS_ROOT = Path(__file__).resolve().parent / "personas"
TASKS = ("decide", "talk", "reflect", "onboard")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def card_hash(card: str) -> str:
    return hashlib.sha256(card.encode("utf-8")).hexdigest()


def load_common(root: Path = PERSONAS_ROOT) -> str:
    return read_text(root / "_common.md")


def load_task(name: str, root: Path = PERSONAS_ROOT) -> str:
    if name not in TASKS:
        raise ValueError(f"unknown task {name!r}; one of {TASKS}")
    return read_text(root / "_tasks" / f"{name}.md")


def population_dir(population_id: str, root: Path = PERSONAS_ROOT) -> Path:
    return root / population_id


def list_codes(population_id: str, root: Path = PERSONAS_ROOT) -> list[str]:
    pop = population_dir(population_id, root)
    if not pop.exists():
        return []
    return sorted(p.name for p in pop.iterdir() if p.is_dir() and (p / "persona.yaml").exists())


STORY_FILES = ("life.yaml", "story.md", "summary.md")


def read_story_files(population_id: str, code: str, root: Path = PERSONAS_ROOT) -> dict[str, str] | None:
    """A person's written life as raw text, keyed by file name; None until all three exist."""
    folder = population_dir(population_id, root) / code
    if not all((folder / name).exists() for name in STORY_FILES):
        return None
    return {name: read_text(folder / name) for name in STORY_FILES}


def load_seeds(root: Path = PERSONAS_ROOT) -> str:
    """The real-world facts and market history lives are written against, as raw YAML."""
    return read_text(root / "_seeds.yaml")


def list_populations(root: Path = PERSONAS_ROOT) -> list[str]:
    if not root.exists():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(("_", "archetypes")))


__all__ = [
    "PERSONAS_ROOT",
    "STORY_FILES",
    "TASKS",
    "card_hash",
    "list_codes",
    "list_populations",
    "load_common",
    "load_seeds",
    "load_task",
    "population_dir",
    "read_story_files",
    "read_text",
]
