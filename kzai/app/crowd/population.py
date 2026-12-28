"""The population: what a home folder means, and how it becomes a row.

``app/people/homes.py`` reads the folders; this module validates each ``persona.yaml``
against the contract (``app/crowd/spec.py``) and upserts it into the ``personas`` table
(``app.people.models.Persona``) with ``sync_population``. Traits stay a
flat dict for the keys the ledger and the audit already read, and the optional blocks
(reflexes, income, sizes, attention, round, tools, social) ride inside ``traits`` under
their own keys — only when set, so a population without them syncs byte-identical to what
``build_population`` minted and the stored audit does not move.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import yaml
from pydantic import BaseModel, Field

from app.crowd.config import JUDGEMENT_ARCHETYPES
from app.crowd.spec import PersonaHome, PersonaSpec
from app.people.homes import (
    PERSONAS_ROOT,
    TASKS,
    card_hash,
    list_codes,
    load_common,
    load_task,
    population_dir,
    read_story_files,
    read_text,
)
from app.people.life import LifeFacts, life_facts_text, prompt_memories
from app.people.models import Persona
from app.people.stack import assemble_system_prompt

# Trait keys the optional blocks are stored under inside ``Persona.traits``.
BLOCK_KEYS: tuple[str, ...] = ("reflexes", "income", "sizes", "attention", "round", "tools", "social")


# ── the archetype texts ──────────────────────────────────────────────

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



def load_home(population_id: str, code: str, root: Path = PERSONAS_ROOT) -> PersonaHome:
    """Read and validate one folder. Raises on a missing or invalid ``persona.yaml``."""
    folder = population_dir(population_id, root) / code
    yaml_path = folder / "persona.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"no persona.yaml at {yaml_path}")
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    try:
        flat = (raw)
    except ValueError as exc:
        raise ValueError(f"{yaml_path}: {exc}") from exc
    spec = PersonaSpec.model_validate(flat)
    if spec.code != code:
        raise ValueError(f"{yaml_path}: code {spec.code!r} does not match folder {code!r}")
    card = read_text(folder / "card.md")
    story = read_story_files(population_id, code, root)
    life = LifeFacts.model_validate(yaml.safe_load(story["life.yaml"])) if story else None
    return PersonaHome(
        population_id=population_id,
        home_path=f"{population_id}/{code}",
        spec=spec,
        card=card,
        voice=read_text(folder / "voice.md"),
        card_hash=card_hash(card) if card else "",
        life_story=story["story.md"].strip() if story else "",
        life_facts=life_facts_text(life) if life else "",
        memories=prompt_memories(life) if life else [],
        social_role=life.social_role if life else "",
        life=life,
    )


def load_population_homes(population_id: str, root: Path = PERSONAS_ROOT) -> list[PersonaHome]:
    return [load_home(population_id, code, root) for code in list_codes(population_id, root)]


def home_to_persona(home: PersonaHome, created_at: datetime | None = None) -> Persona:
    """The table row a folder stands for. Optional blocks ride in ``traits`` only when set."""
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

class FieldChange(BaseModel):
    """One field of one person that the table and the folder disagree on."""
    field: str               # dotted inside ``traits`` and ``reads``: "traits.backstory"
    stored: Any = None       # None also when the table has no such key
    file: Any = None


class SyncReport(BaseModel):
    population_id: str
    n_homes: int = 0
    n_stored: int = 0
    new: list[str] = Field(default_factory=list)
    changed: list[str] = Field(default_factory=list)
    unchanged: list[str] = Field(default_factory=list)
    only_in_table: list[str] = Field(default_factory=list)
    changes: dict[str, list[FieldChange]] = Field(default_factory=dict)   # the changed people only
    confirm_code: str | None = None      # names exactly this difference; None when there is none
    applied: bool = False

    @property
    def stale(self) -> bool:
        """The next run would read something else than the folders say. An empty table is not
        stale: the first run fills it from the folders (``ensure_population``)."""
        return self.n_stored > 0 and bool(self.new or self.changed)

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


def field_changes(stored: Persona, home: Persona) -> list[FieldChange]:
    """Every field ``diff_homes`` compares and finds different. Pure."""
    out: list[FieldChange] = []

    def walk(path: str, a: Any, b: Any) -> None:
        if a == b:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(set(a) | set(b)):
                walk(f"{path}.{key}" if path else key, a.get(key), b.get(key))
            return
        out.append(FieldChange(field=path, stored=a, file=b))

    walk("", stored.model_dump(exclude=_COMPARE_EXCLUDE), home.model_dump(exclude=_COMPARE_EXCLUDE))
    return out


def stale_rows_warning(stored: Iterable[Persona], homes: Iterable[PersonaHome]) -> str | None:
    """The run's own note when a person decided from a row their folder no longer matches.
    Names people and fields, not the texts. None when every row matches."""
    by_code = {p.persona_code: p for p in stored}
    parts = []
    for home in homes:
        row = by_code.get(home.spec.code)
        if row is None:
            parts.append(f"{home.spec.code} (no row)")
        elif changes := field_changes(row, home_to_persona(home)):
            parts.append(f"{home.spec.code} ({', '.join(c.field for c in changes)})")
    if not parts:
        return None
    return f"Stored persona rows differ from their files, and the run read the rows: {'; '.join(parts)}"


def _confirm_code(stored: dict[str, Persona], rows: Iterable[Persona]) -> str:
    """Short fingerprint of the old and new rows, so an approval covers only what was shown."""
    pairs = {
        r.persona_code: [
            stored[r.persona_code].model_dump(mode="json", exclude=_COMPARE_EXCLUDE) if r.persona_code in stored else None,
            r.model_dump(mode="json", exclude=_COMPARE_EXCLUDE),
        ]
        for r in rows
    }
    return hashlib.sha256(json.dumps(pairs, sort_keys=True).encode()).hexdigest()[:8]


async def sync_population(
    store, population_id: str, apply: bool = False, root: Path = PERSONAS_ROOT, confirm: str | None = None,
) -> SyncReport:
    """Upsert every folder of a population into ``personas``. Idempotent: a second
    run finds everything unchanged and writes nothing new. Never deletes a row —
    a person only in the table is reported, not removed. With ``confirm``, writes only when
    it is the code of the difference found now; otherwise ``applied`` is False."""
    homes = load_population_homes(population_id, root)
    stored = await store.fetch_personas(population_id)
    created = {p.persona_code: p.created_at for p in stored}
    rows = [home_to_persona(h, created.get(h.spec.code)) for h in homes]
    new, changed, unchanged, only_table = diff_homes(stored, rows)
    by_code = {p.persona_code: p for p in stored}
    touched = [r for r in rows if r.persona_code in {*new, *changed}]
    code = _confirm_code(by_code, touched) if touched else None
    if touched and confirm is not None and confirm != code:
        apply = False
    if apply and touched:
        await store.upsert_personas(touched)
    return SyncReport(
        population_id=population_id, n_homes=len(homes), n_stored=len(stored), new=new, changed=changed,
        unchanged=unchanged, only_in_table=only_table, applied=apply, confirm_code=code,
        changes={r.persona_code: field_changes(by_code[r.persona_code], r) for r in touched if r.persona_code in by_code},
    )


class JudgementStack:
    """The texts of one population's home folders, loaded once per run, and the
    six-layer system prompt they assemble for each person."""

    def __init__(self, population_id: str, root: Path = PERSONAS_ROOT) -> None:
        self.population_id = population_id
        self.homes = {h.spec.code: h for h in load_population_homes(population_id, root)}
        self.common = load_common(root)
        self.tasks = {name: load_task(name, root) for name in TASKS}
        self.task = self.tasks["decide"]
        self.card_overrides: dict[str, str] = {}      # agency gate: card swaps

    def uses_judgement(self, persona: Persona) -> bool:
        """A person decides by judgement when they have a home, a conviction -> size table
        (a person without one cannot be asked for a conviction: ``crowd-v1`` keeps the
        checklist) and their archetype is switched on."""
        return (
            persona.home_path is not None
            and persona.persona_code in self.homes
            and bool(persona.traits.get("sizes"))
            and persona.archetype in JUDGEMENT_ARCHETYPES
        )

    def life_written(self, code: str) -> bool:
        """Does this person have a written life? Then the life speaks for them, not a type."""
        home = self.homes.get(code)
        return bool(home and home.life_story)

    def system_prompt(self, persona: Persona, beliefs: list[str] | None = None, task: str = "decide",
                      weeks: list[str] | None = None, months: list[str] | None = None) -> str:
        """The person's layers. A person with a written life gets no archetype or sub-type text and
        no card: those describe how a type reacts to a day, and a real person reacts from their own
        history. The type stays in the data, for analysis, and out of the prompt."""
        home = self.homes[persona.persona_code]
        if self.life_written(persona.persona_code):
            task_text = life_task(self.tasks[task]) if task == "decide" else self.tasks[task]
            return assemble_system_prompt(
                self.common, "", "", "", beliefs, home.voice, task_text,
                life=home.life_story, facts=home.life_facts, memories=home.memories, weeks=weeks, months=months,
            )
        card = self.card_overrides.get(persona.persona_code, home.card)
        return assemble_system_prompt(
            self.common, load_archetype_base(persona.archetype),
            load_subtype(persona.archetype, home.spec.subtype), card, beliefs, home.voice, self.tasks[task],
        )


# The journal of a person with a written life is a line in their own notebook, not a report:
# the type populations ask for a number in it, which turned every line into "BTC is down
# X% and I ...". Numbers stay allowed and must still come from the input.
TYPE_JOURNAL = ('"journal": "<1-2 first-person sentences in your voice: what you expect next and what you did '
                'about it, citing at least one number from the input>"')
LIFE_JOURNAL = (
    '"journal": "<one or two sentences for your own notebook tonight, written the way your voice says you '
    'write: what you expect next, what you did about it and how that sits with you. A number only if it matters '
    'to you, and only one from your input>"'
)
LIFE_JOURNAL_RULE = (
    "- `my_journal` holds the lines you wrote in your notebook. Tonight's line is new: do not reuse\n"
    "  their openings or their phrases.\n"
    "- Your life shapes how a day feels to you, but the notebook line is about the money. You do not\n"
    "  write your private story into it.\n"
)


def life_task(task_text: str) -> str:
    """The decide task as a person with a written life reads it."""
    if TYPE_JOURNAL not in task_text:
        raise ValueError("decide.md no longer holds the journal line life_task replaces")
    return task_text.replace(TYPE_JOURNAL, LIFE_JOURNAL).rstrip("\n") + "\n" + LIFE_JOURNAL_RULE


def load_judgement_stack(population_id: str) -> JudgementStack | None:
    """The stack for a population with home folders; None for one minted from the RNG stream."""
    return JudgementStack(population_id) if list_codes(population_id) else None


__all__ = [
    "JudgementStack",
    "load_judgement_stack",
    "BLOCK_KEYS",
    "FieldChange",
    "SyncReport",
    "diff_homes",
    "field_changes",
    "home_to_persona",
    "list_subtypes",
    "load_archetype_base",
    "load_home",
    "load_population_homes",
    "load_subtype",
    "spec_to_yaml",
    "stale_rows_warning",
    "sync_population",
    "write_home",
]
