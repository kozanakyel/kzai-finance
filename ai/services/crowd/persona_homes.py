"""Persona home folders (plan 019 stage 1): read, validate, write and sync.

    ai/prompts/simulation/personas/
    ├── _common.md                 shared rules for every person
    ├── _tasks/<task>.md           decide · talk · reflect · onboard
    ├── archetypes/<archetype>/base.md
    │   └── subtypes/<subtype>.md
    └── <population>/<CODE>/       persona.yaml · card.md · voice.md

The folder is the source of a person; ``sync_population`` upserts it into the
``personas`` table (``core.domain.crowd.Persona``). Traits stay a flat dict for the
keys the ledger and the audit already read, and the stage 2+ blocks (reflexes,
income, sizes, attention, round, tools, social) ride inside ``traits`` under their
own keys — only when set, so a population without them syncs byte-identical to what
``build_population`` minted and the stored audit does not move.

File reading lives here, not in ``ai/prompts/`` (prompt modules are pure strings
and builders) and not in ``core`` (no YAML, no I/O).
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Iterable

import yaml
from pydantic import BaseModel, Field

from core.domain.crowd import Persona
from core.domain.persona_home import PersonaHome, PersonaSpec

PERSONAS_ROOT = Path(__file__).resolve().parents[2] / "prompts" / "simulation" / "personas"
TASKS = ("decide", "talk", "reflect", "onboard")
# Trait keys the stage 2+ blocks are stored under inside ``Persona.traits``.
BLOCK_KEYS: tuple[str, ...] = ("reflexes", "income", "sizes", "attention", "round", "tools", "social")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def card_hash(card: str) -> str:
    return hashlib.sha256(card.encode("utf-8")).hexdigest()


# ── prompt material (strings only; the stack is assembled in ai/prompts) ──────

def load_common(root: Path = PERSONAS_ROOT) -> str:
    return _read(root / "_common.md")


def load_task(name: str, root: Path = PERSONAS_ROOT) -> str:
    if name not in TASKS:
        raise ValueError(f"unknown task {name!r}; one of {TASKS}")
    return _read(root / "_tasks" / f"{name}.md")


def load_archetype_base(archetype: str, root: Path = PERSONAS_ROOT) -> str:
    return _read(root / "archetypes" / archetype / "base.md")


def load_subtype(archetype: str, subtype: str, root: Path = PERSONAS_ROOT) -> str:
    return _read(root / "archetypes" / archetype / "subtypes" / f"{subtype}.md")


def list_subtypes(root: Path = PERSONAS_ROOT) -> dict[str, list[str]]:
    """archetype -> sub-type file names present on disk."""
    out: dict[str, list[str]] = {}
    arch_root = root / "archetypes"
    if not arch_root.exists():
        return out
    for arch_dir in sorted(p for p in arch_root.iterdir() if p.is_dir()):
        sub = arch_dir / "subtypes"
        out[arch_dir.name] = sorted(p.stem for p in sub.glob("*.md")) if sub.exists() else []
    return out


# ── homes ─────────────────────────────────────────────────────────────────────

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


def load_home(population_id: str, code: str, root: Path = PERSONAS_ROOT) -> PersonaHome:
    """Read and validate one folder. Raises on a missing or invalid ``persona.yaml``."""
    folder = population_dir(population_id, root) / code
    yaml_path = folder / "persona.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"no persona.yaml at {yaml_path}")
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    spec = PersonaSpec.model_validate(raw)
    if spec.code != code:
        raise ValueError(f"{yaml_path}: code {spec.code!r} does not match folder {code!r}")
    card = _read(folder / "card.md")
    return PersonaHome(
        population_id=population_id,
        home_path=f"{population_id}/{code}",
        spec=spec,
        card=card,
        voice=_read(folder / "voice.md"),
        card_hash=card_hash(card) if card else "",
    )


def load_population_homes(population_id: str, root: Path = PERSONAS_ROOT) -> list[PersonaHome]:
    return [load_home(population_id, code, root) for code in list_codes(population_id, root)]


def home_to_persona(home: PersonaHome, symbol: str, created_at: datetime | None = None) -> Persona:
    """The table row a folder stands for. Stage 2+ blocks ride in ``traits`` only when set."""
    spec = home.spec
    traits: dict = {"backstory": spec.backstory, **spec.traits}
    for key in BLOCK_KEYS:
        block = getattr(spec, key)
        if block is None:
            continue
        traits[key] = block if isinstance(block, str) else block.model_dump(mode="json", exclude_none=True)
    return Persona(
        population_id=home.population_id,
        persona_code=spec.code,
        symbol=symbol,
        archetype=spec.archetype,
        model_provider=spec.model_provider,
        model=spec.model_name,
        reasoning_effort=spec.reasoning_effort,
        traits=traits,
        reads=dict(spec.reads),
        sees_whale_alert=spec.sees_whale_alert,
        sees_retail_chatter=spec.sees_retail_chatter,
        initial_cash_usd=spec.wallet.initial_cash_usd,
        initial_btc_fraction=spec.wallet.initial_btc_fraction,
        created_at=created_at or datetime.utcnow(),
        subtype=spec.subtype,
        home_path=home.home_path,
        card_hash=home.card_hash or None,
    )


def spec_to_yaml(spec: PersonaSpec) -> str:
    data = spec.model_dump(mode="json", exclude_none=True)
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100)


def write_home(home: PersonaHome, root: Path = PERSONAS_ROOT, overwrite_prose: bool = False) -> Path:
    """Write a folder. The yaml is always rewritten; ``card.md`` / ``voice.md`` are
    written when missing (or when ``overwrite_prose``), so a re-mint never erases a
    reviewed card."""
    folder = root / home.home_path
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "persona.yaml").write_text(spec_to_yaml(home.spec), encoding="utf-8")
    for name, text in (("card.md", home.card), ("voice.md", home.voice)):
        path = folder / name
        if text and (overwrite_prose or not path.exists()):
            path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return folder


# ── sync: folders -> personas table ──────────────────────────────────────────

class SyncReport(BaseModel):
    population_id: str
    n_homes: int = 0
    new: list[str] = Field(default_factory=list)
    changed: list[str] = Field(default_factory=list)
    unchanged: list[str] = Field(default_factory=list)
    only_in_table: list[str] = Field(default_factory=list)
    applied: bool = False

    def summary(self) -> str:
        return (
            f"{self.population_id}: {self.n_homes} homes · new {len(self.new)} · changed {len(self.changed)} · "
            f"unchanged {len(self.unchanged)} · only in table {len(self.only_in_table)} · "
            f"{'written' if self.applied else 'dry run'}"
        )


_COMPARE_EXCLUDE = {"created_at"}


def diff_homes(stored: Iterable[Persona], homes: Iterable[Persona]) -> tuple[list[str], list[str], list[str], list[str]]:
    """``(new, changed, unchanged, only_in_table)`` by persona code. Pure."""
    by_code = {p.persona_code: p for p in stored}
    new, changed, unchanged = [], [], []
    seen = set()
    for h in homes:
        seen.add(h.persona_code)
        cur = by_code.get(h.persona_code)
        if cur is None:
            new.append(h.persona_code)
        elif cur.model_dump(exclude=_COMPARE_EXCLUDE) == h.model_dump(exclude=_COMPARE_EXCLUDE):
            unchanged.append(h.persona_code)
        else:
            changed.append(h.persona_code)
    only_in_table = sorted(c for c in by_code if c not in seen)
    return new, changed, unchanged, only_in_table


async def sync_population(
    store, population_id: str, symbol: str, apply: bool = False, root: Path = PERSONAS_ROOT
) -> SyncReport:
    """Upsert every folder of a population into ``personas``. Idempotent: a second
    run finds everything unchanged and writes nothing new. Never deletes a row —
    a person only in the table is reported, not removed."""
    homes = load_population_homes(population_id, root)
    stored = await store.fetch_personas(population_id)
    created = {p.persona_code: p.created_at for p in stored}
    rows = [home_to_persona(h, symbol, created.get(h.spec.code)) for h in homes]
    new, changed, unchanged, only_table = diff_homes(stored, rows)
    report = SyncReport(
        population_id=population_id, n_homes=len(homes), new=new, changed=changed,
        unchanged=unchanged, only_in_table=only_table, applied=apply,
    )
    if apply and (new or changed):
        touched = set(new) | set(changed)
        await store.upsert_personas([r for r in rows if r.persona_code in touched])
    return report


__all__ = [
    "BLOCK_KEYS",
    "PERSONAS_ROOT",
    "SyncReport",
    "TASKS",
    "card_hash",
    "diff_homes",
    "home_to_persona",
    "list_codes",
    "list_populations",
    "list_subtypes",
    "load_archetype_base",
    "load_common",
    "load_home",
    "load_population_homes",
    "load_subtype",
    "load_task",
    "population_dir",
    "spec_to_yaml",
    "sync_population",
    "write_home",
]
