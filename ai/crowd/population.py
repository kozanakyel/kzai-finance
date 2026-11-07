"""The BTC population (plan 019 stage 1): what a home folder means, and how it becomes a row.

The society layer reads the folders (``ai/society/population.py``); this module validates
each ``persona.yaml`` against the BTC contract (``core/crowd/spec.py``) and upserts it into
the ``personas`` table (``core.crowd.models.Persona``) with ``sync_population``. Traits stay a
flat dict for the keys the ledger and the audit already read, and the stage 2+ blocks
(reflexes, income, sizes, attention, round, tools, social) ride inside ``traits`` under
their own keys — only when set, so a population without them syncs byte-identical to what
``build_population`` minted and the stored audit does not move.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

import yaml
from pydantic import BaseModel, Field

from ai.society.population import PERSONAS_ROOT, card_hash, list_codes, population_dir, read_text
from core.crowd.models import Persona
from core.crowd.spec import PersonaHome, PersonaSpec

# Trait keys the stage 2+ blocks are stored under inside ``Persona.traits``.
BLOCK_KEYS: tuple[str, ...] = ("reflexes", "income", "sizes", "attention", "round", "tools", "social")


# ── the arena's archetype texts ──────────────────────────────────────────────

def load_archetype_base(archetype: str, root: Path = PERSONAS_ROOT) -> str:
    return read_text(root / "archetypes" / archetype / "base.md")


def load_subtype(archetype: str, subtype: str, root: Path = PERSONAS_ROOT) -> str:
    return read_text(root / "archetypes" / archetype / "subtypes" / f"{subtype}.md")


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

# Keys a ``persona.yaml`` may nest under ``arena: {btc: {...}}`` (plan 020 stage A).
ARENA_KEY = "btc"
ARENA_FIELDS: tuple[str, ...] = ("wallet", "reads", "sees_whale_alert", "sees_retail_chatter", "reflexes", "sizes")


def hoist_arena(raw: dict) -> dict:
    """Return the flat ``PersonaSpec`` dict for either yaml shape (plan 020 stage A).

    The BTC stake may sit at the top level (every folder today) or under
    ``arena: {btc: {...}}``; the nested keys are lifted to the top level. A key given in
    both places, or a nested key outside ``ARENA_FIELDS``, is a ``ValueError``. Pure: the
    input dict is not modified.
    """
    if "arena" not in raw:
        return raw
    flat = {k: v for k, v in raw.items() if k != "arena"}
    arena = raw["arena"] or {}
    if not isinstance(arena, dict):
        raise ValueError("arena must be a mapping of arena name -> block")
    block = arena.get(ARENA_KEY) or {}
    if not isinstance(block, dict):
        raise ValueError(f"arena.{ARENA_KEY} must be a mapping")
    unknown = sorted(k for k in block if k not in ARENA_FIELDS)
    if unknown:
        raise ValueError(f"arena.{ARENA_KEY} holds keys outside the stake: {unknown}")
    for key, value in block.items():
        if key in flat:
            raise ValueError(f"{key!r} is given both at the top level and under arena.{ARENA_KEY}")
        flat[key] = value
    return flat


def load_home(population_id: str, code: str, root: Path = PERSONAS_ROOT) -> PersonaHome:
    """Read and validate one folder. Raises on a missing or invalid ``persona.yaml``."""
    folder = population_dir(population_id, root) / code
    yaml_path = folder / "persona.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"no persona.yaml at {yaml_path}")
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    try:
        flat = hoist_arena(raw)
    except ValueError as exc:
        raise ValueError(f"{yaml_path}: {exc}") from exc
    spec = PersonaSpec.model_validate(flat)
    if spec.code != code:
        raise ValueError(f"{yaml_path}: code {spec.code!r} does not match folder {code!r}")
    card = read_text(folder / "card.md")
    return PersonaHome(
        population_id=population_id,
        home_path=f"{population_id}/{code}",
        spec=spec,
        card=card,
        voice=read_text(folder / "voice.md"),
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
        initial_asset_fraction=spec.wallet.initial_asset_fraction,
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
    stored = [p.model_copy(update={"symbol": symbol}) for p in await store.fetch_personas(population_id)]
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
    "ARENA_FIELDS",
    "ARENA_KEY",
    "BLOCK_KEYS",
    "SyncReport",
    "diff_homes",
    "hoist_arena",
    "home_to_persona",
    "list_subtypes",
    "load_archetype_base",
    "load_home",
    "load_population_homes",
    "load_subtype",
    "spec_to_yaml",
    "sync_population",
    "write_home",
]
