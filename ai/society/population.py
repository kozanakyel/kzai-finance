"""The population on disk (plan 019 stage 1): one folder per person. File reading only.

    ai/prompts/simulation/personas/
    ├── _common.md                 shared rules for every person
    ├── _tasks/<task>.md           decide · talk · reflect · onboard
    ├── archetypes/<archetype>/    (the BTC arena's archetype texts)
    └── <population>/<CODE>/       persona.yaml · card.md · voice.md

This is the society layer's view of a population: which people exist, their card and
voice, the shared rules and the task texts. What a ``persona.yaml`` means — wallet,
archetype, reflexes — and how a folder becomes a ``personas`` row is the arena's job
(``ai/crowd/population.py``).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

PERSONAS_ROOT = Path(__file__).resolve().parents[1] / "prompts" / "simulation" / "personas"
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


def list_populations(root: Path = PERSONAS_ROOT) -> list[str]:
    if not root.exists():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(("_", "archetypes")))


__all__ = [
    "PERSONAS_ROOT",
    "TASKS",
    "card_hash",
    "list_codes",
    "list_populations",
    "load_common",
    "load_task",
    "population_dir",
    "read_text",
]
