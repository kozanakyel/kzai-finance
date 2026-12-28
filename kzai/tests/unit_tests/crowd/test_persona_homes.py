"""Persona home folders — free tier, no DB, no model.

The folders under ``app/people/personas/`` are the source of a person.
These tests pin: the yaml contract, that every committed folder loads, the 38-person
matrix, that ``crowd-v1`` folders say exactly what the RNG-stream builder says (so a
sync changes no stored audit), per-person seeding, idempotent sync, and the stack.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from app.crowd import population as homes
from app.crowd.config import (
    ARCHETYPE_TEMPLATES,
    DEFAULT_POPULATION_ID,
    HEAD_COUNTS_V2,
    POPULATION_SIZE_V2,
    SUBTYPE_TEMPLATES,
    subtypes_of,
)
from app.crowd.population_builder import build_population
from app.crowd.spec import PersonaSpec
from app.finance.rules import Sizes
from app.market.newspaper.newspaper_digest import NEWSPAPER_THEMES
from app.people import homes as society_homes
from app.people.stack import (
    LAYER_SEPARATOR,
    assemble_system_prompt,
)

pytestmark = pytest.mark.free

SYM = "BTCUSDT"


class _Store:
    def __init__(self, personas=()):
        self.personas = {p.persona_code: p for p in personas}
        self.upserts = 0

    async def fetch_personas(self, population_id):
        return [p for p in self.personas.values() if p.population_id == population_id]

    async def upsert_personas(self, personas):
        self.upserts += 1
        for p in personas:
            self.personas[p.persona_code] = p


# ── the yaml contract ────────────────────────────────────────────────────────

def test_persona_yaml_contract_rejects_what_it_must() -> None:
    base = {"code": "X-01", "archetype": "speculator", "subtype": "fader", "model": "openai:gpt-5-mini",
            "wallet": {"initial_cash_usd": 100.0}}
    PersonaSpec.model_validate(base)
    with pytest.raises(ValueError):
        PersonaSpec.model_validate({**base, "model": "gpt-5-mini"})            # provider missing
    with pytest.raises(ValueError):
        PersonaSpec.model_validate({**base, "reads": {"social_pulse": "skim"}})  # unknown depth
    with pytest.raises(ValueError):
        PersonaSpec.model_validate({**base, "reflexes": {"dca": {"weekday": 0}}})   # no amount
    with pytest.raises(ValueError):
        PersonaSpec.model_validate({**base, "income": {"usd": 10, "every": "weekly"}})  # no weekday
    with pytest.raises(ValueError):
        Sizes(buy={"light": 10, "normal": 5, "heavy": 20}, sell={"light": 1, "normal": 2, "heavy": 3})
    spec = PersonaSpec.model_validate(base)
    assert spec.reflexes is None and spec.sizes is None and spec.round is None, "unset blocks stay None"


def test_every_committed_folder_loads_and_matches_its_code() -> None:
    for population in society_homes.list_populations():
        loaded = homes.load_population_homes(population)
        assert loaded, population
        for h in loaded:
            assert h.home_path == f"{population}/{h.spec.code}"
            assert h.spec.archetype in ARCHETYPE_TEMPLATES
            assert h.spec.subtype in SUBTYPE_TEMPLATES
            assert SUBTYPE_TEMPLATES[h.spec.subtype].archetype == h.spec.archetype, h.spec.code
            assert set(h.spec.reads) <= set(NEWSPAPER_THEMES), h.spec.code
            assert h.card and h.card_hash == society_homes.card_hash(h.card)


def test_a_bad_yaml_is_refused_not_repaired(tmp_path: Path) -> None:
    folder = tmp_path / "pop" / "SPEC-09"
    folder.mkdir(parents=True)
    (folder / "persona.yaml").write_text(yaml.safe_dump({"code": "SPEC-01", "archetype": "speculator", "subtype": "fader",
                                                          "model": "openai:gpt-5-mini", "wallet": {"initial_cash_usd": 1}}))
    with pytest.raises(ValueError):
        homes.load_home("pop", "SPEC-09", tmp_path)       # code does not match the folder
    with pytest.raises(FileNotFoundError):
        homes.load_home("pop", "SPEC-10", tmp_path)


# ── the 38-person matrix ─────────────────────────────────────────────────────

def test_head_counts_are_explicit_and_the_subtype_matrix_sums_to_them() -> None:
    assert POPULATION_SIZE_V2 == 38
    assert HEAD_COUNTS_V2["whale_accumulator"] == 3
    for archetype, n in HEAD_COUNTS_V2.items():
        assert sum(t.count for t in subtypes_of(archetype)) == n, archetype
    assert len(SUBTYPE_TEMPLATES) == 21
    for t in SUBTYPE_TEMPLATES.values():
        assert t.round in ("A", "B")
        assert 0 <= t.attention[0] <= t.attention[1] <= 1
        assert t.sizes_buy[0] <= t.sizes_buy[1] <= t.sizes_buy[2] <= 100
        if t.reads:
            assert set(t.reads) <= set(NEWSPAPER_THEMES), t.name


def test_crowd_v2_folders_follow_the_matrix_and_keep_the_codes() -> None:
    loaded = homes.load_population_homes("crowd-v2")
    assert len(loaded) == POPULATION_SIZE_V2
    by_arch = Counter(h.spec.archetype for h in loaded)
    assert by_arch == Counter(HEAD_COUNTS_V2)
    by_sub = Counter(h.spec.subtype for h in loaded)
    assert by_sub == Counter({t.name: t.count for t in SUBTYPE_TEMPLATES.values()})
    v1_codes = {h.spec.code for h in homes.load_population_homes("crowd-v1")}
    v2_codes = {h.spec.code for h in loaded}
    assert v1_codes < v2_codes and v2_codes - v1_codes == {"WHALE-02", "WHALE-03"}
    # Same total capital, and the whale cohort's total is unchanged by the split.
    whales = [h.spec.wallet.initial_cash_usd for h in loaded if h.spec.archetype == "whale_accumulator"]
    v1_whale = sum(p.initial_cash_usd for p in build_population("crowd-v1") if p.archetype == "whale_accumulator")
    assert sum(whales) == pytest.approx(v1_whale, rel=1e-6)
    assert sum(h.spec.wallet.initial_cash_usd for h in loaded) == pytest.approx(10_000_000.0, rel=1e-6)
    # The social graph only names people who exist, and friendships are mutual.
    by_code = {h.spec.code: h for h in loaded}
    for h in loaded:
        social = h.spec.social
        assert social is not None
        for code in social.follows + list(social.friends):
            assert code in by_code, (h.spec.code, code)
            assert code != h.spec.code
        for friend in social.friends:
            assert h.spec.code in by_code[friend].spec.social.friends, (h.spec.code, friend)
    rounds = {h.spec.round for h in loaded}
    assert rounds == {"A", "B"}
    assert sum(1 for h in loaded if h.spec.round == "A") == 6, "the plan's six early movers"


def test_crowd_v2_draws_are_per_person_and_a_rename_moves_nobody_else() -> None:
    """Minting from folders means WHALE-02 appearing cannot shift METH-04's wallet:
    every draw is seeded by population and code, not by position in one stream."""
    import importlib
    mint = importlib.import_module("scripts.mint_persona_homes")
    a = {h.spec.code: h.spec for h in mint.mint_v2("crowd-v2")}
    b = {h.spec.code: h.spec for h in mint.mint_v2("crowd-v2")}
    assert a == b, "deterministic"
    on_disk = {h.spec.code: h.spec for h in homes.load_population_homes("crowd-v2")}
    assert a == on_disk, "the committed folders are what the mint produces"
    # Dropping one whale from the split changes whale wallets only.
    original = dict(mint.WHALE_SHARES)
    try:
        mint.WHALE_SHARES.update({"WHALE-01": 0.6, "WHALE-02": 0.3, "WHALE-03": 0.1})
        shifted = {h.spec.code: h.spec for h in mint.mint_v2("crowd-v2")}
    finally:
        mint.WHALE_SHARES.clear()
        mint.WHALE_SHARES.update(original)
    for code, spec in a.items():
        if spec.archetype == "whale_accumulator":
            continue
        assert shifted[code] == spec, code


# ── crowd-v1: folders say what the table says ──────────────────────────────────

def test_crowd_v1_folders_reproduce_the_rng_stream_roster_exactly() -> None:
    """Syncing the folders changes nothing the audit reads —
    traits, reads, wallets and models equal what ``build_population`` minted."""
    built = {p.persona_code: p for p in build_population("crowd-v1", seed=42)}
    loaded = homes.load_population_homes("crowd-v1")
    assert len(loaded) == len(built) == 36
    for h in loaded:
        p = homes.home_to_persona(h, built[h.spec.code].created_at)
        b = built[h.spec.code]
        assert p.traits == b.traits, h.spec.code
        assert p.reads == b.reads and p.model_key == b.model_key and p.reasoning_effort == b.reasoning_effort
        assert p.initial_cash_usd == b.initial_cash_usd and p.initial_asset_fraction == b.initial_asset_fraction
        assert (p.sees_whale_alert, p.sees_retail_chatter) == (b.sees_whale_alert, b.sees_retail_chatter)
        assert p.subtype and p.home_path == f"crowd-v1/{h.spec.code}" and p.card_hash
        assert not any(k in p.traits for k in homes.BLOCK_KEYS), "no optional blocks on crowd-v1"


def test_default_population_is_the_written_lives_crowd() -> None:
    assert DEFAULT_POPULATION_ID == "crowd-v3", "written lives replace crowd-v2 (2026-11-09)"


# ── sync ─────────────────────────────────────────────────────────────────────

async def test_sync_is_idempotent_and_never_deletes() -> None:
    store = _Store()
    first = await homes.sync_population(store, "crowd-v2", apply=True)
    assert first.n_homes == 38 and len(first.new) == 38 and store.upserts == 1
    second = await homes.sync_population(store, "crowd-v2", apply=True)
    assert second.new == [] and second.changed == [] and len(second.unchanged) == 38
    assert store.upserts == 1, "nothing to write the second time"
    # A row the folders no longer carry is reported, never removed.
    ghost = store.personas["FOMO-01"].model_copy(update={"persona_code": "FOMO-99"})
    store.personas["FOMO-99"] = ghost
    third = await homes.sync_population(store, "crowd-v2", apply=False)
    assert third.only_in_table == ["FOMO-99"] and "FOMO-99" in store.personas
    assert "dry run" in third.summary()


async def test_sync_keeps_created_at_and_reports_a_changed_card(tmp_path: Path) -> None:
    created = datetime(2026, 9, 17, 12, 0)
    v1 = homes.load_home("crowd-v1", "CAUT-04")
    store = _Store([homes.home_to_persona(v1, created)])
    # Copy the folder, change only the card, sync from the copy.
    folder = tmp_path / "crowd-v1" / "CAUT-04"
    folder.mkdir(parents=True)
    (folder / "persona.yaml").write_text(homes.spec_to_yaml(v1.spec), encoding="utf-8")
    (folder / "card.md").write_text("I teach chemistry and I read the regulatory page first.\n", encoding="utf-8")
    report = await homes.sync_population(store, "crowd-v1", apply=True, root=tmp_path)
    assert report.changed == ["CAUT-04"]
    stored = store.personas["CAUT-04"]
    assert stored.created_at == created, "sync never rewrites when a person was minted"
    assert stored.card_hash == society_homes.card_hash("I teach chemistry and I read the regulatory page first.\n")
    assert stored.traits == homes.home_to_persona(v1).traits, "a card change touches no number"


async def _stale_store() -> _Store:
    """crowd-v3 as synced, then one person's row left behind on an older introduction."""
    store = _Store()
    await homes.sync_population(store, "crowd-v3", apply=True)
    row = store.personas["PANIC-01"]
    store.personas["PANIC-01"] = row.model_copy(update={"traits": {**row.traits, "backstory": "old introduction"}})
    store.upserts = 0
    return store


async def test_a_stale_row_is_named_by_field_and_its_code_covers_only_that_difference() -> None:
    store = await _stale_store()
    file_text = homes.load_home("crowd-v3", "PANIC-01").spec.backstory
    seen = await homes.sync_population(store, "crowd-v3")
    assert seen.stale and seen.changed == ["PANIC-01"]
    [change] = seen.changes["PANIC-01"]
    assert (change.field, change.stored, change.file) == ("traits.backstory", "old introduction", file_text)
    # The table moved after the code was shown: the old approval no longer writes.
    row = store.personas["PANIC-02"]
    store.personas["PANIC-02"] = row.model_copy(update={"model": "another-model"})
    refused = await homes.sync_population(store, "crowd-v3", apply=True, confirm=seen.confirm_code)
    assert not refused.applied and store.upserts == 0 and refused.confirm_code != seen.confirm_code
    done = await homes.sync_population(store, "crowd-v3", apply=True, confirm=refused.confirm_code)
    assert done.applied and store.personas["PANIC-01"].traits["backstory"] == file_text
    after = await homes.sync_population(store, "crowd-v3")
    assert not after.stale and after.confirm_code is None and after.changes == {}


async def test_an_empty_table_is_not_stale_but_a_missing_person_is() -> None:
    store = _Store()
    first = await homes.sync_population(store, "crowd-v3")
    assert len(first.new) == 38 and not first.stale, "the first run mints them"
    await homes.sync_population(store, "crowd-v3", apply=True)
    del store.personas["CAUT-10"]
    assert (await homes.sync_population(store, "crowd-v3")).stale, "nothing adds a person to a filled table by itself"


async def test_the_sync_command_only_writes_with_the_code_it_printed(capsys) -> None:
    import main

    store = await _stale_store()
    store.initialized = []

    async def initialize(create_tables=True):
        store.initialized.append(create_tables)

    store.initialize = initialize

    async def run(*argv: str) -> int:
        return await main.handle_personas_sync_command(main.parse_args(["personas-sync", *argv]), store)

    assert await run() == 3 and store.initialized == [False], "the comparison creates no table"
    out = capsys.readouterr().out
    assert "PANIC-01 traits.backstory" in out and "old introduction" in out
    code = out.split("confirm code: ")[1].split()[0]
    assert await run("--apply") == 3 and await run("--apply", "--confirm", "00000000") == 3
    assert store.upserts == 0, "no code or a wrong one writes nothing"
    assert await run("--confirm", code) == 0 and store.upserts == 0, "an approved difference passes the check, unwritten"
    assert await run("--apply", "--confirm", code) == 0 and store.upserts == 1
    assert await run() == 0


async def test_stale_rows_are_the_exit_code_of_the_command(monkeypatch) -> None:
    """The deploy reads the exit code, so the handler's answer has to leave the process."""
    import main

    async def stale(args):
        return 3

    monkeypatch.setattr(main, "handle_personas_sync_command", stale)
    with pytest.raises(SystemExit) as stop:
        await main.main_async(["personas-sync"])
    assert stop.value.code == 3


# ── the prompt stack ──────────────────────────────────

def test_stack_layers_shared_first_personal_last_and_skips_empty_layers() -> None:
    common, base, sub = society_homes.load_common(), homes.load_archetype_base("cautious_investor"), homes.load_subtype("cautious_investor", "regulatory_worrier")
    assert common and base and sub
    card = homes.load_home("crowd-v2", "CAUT-04").card
    prompt = assemble_system_prompt(common, base, sub, card, beliefs=None, voice="Dry.", task=society_homes.load_task("decide"))
    parts = prompt.split(LAYER_SEPARATOR)
    assert parts[0].startswith("# Common rules") and parts[1].startswith("# Archetype") and parts[2].startswith("# Sub-type")
    assert parts[3].startswith("# My card") and parts[4].startswith("# My voice") and parts[5].startswith("# Task: decide")
    assert "# What I wrote to myself last Sunday" not in prompt
    with_beliefs = assemble_system_prompt(common, base, sub, card, beliefs=["Filings move me."])
    assert "# What I wrote to myself last Sunday" in with_beliefs and "- Filings move me." in with_beliefs
    assert prompt.index("# Common rules") < prompt.index("# My card"), "shared before personal"
    for task in society_homes.TASKS:
        assert society_homes.load_task(task).startswith(f"# Task: {task}")
    with pytest.raises(ValueError):
        society_homes.load_task("gossip")


def test_every_archetype_and_subtype_has_prose_and_caps_match_the_spec() -> None:
    from app.crowd.config import ARCHETYPE_LIMITS

    on_disk = homes.list_subtypes()
    for archetype, spec in ARCHETYPE_LIMITS.items():
        base = homes.load_archetype_base(archetype)
        assert base.startswith("# Archetype"), archetype
        assert "Hard caps" in base and "TRIGGERS" not in base, "tendencies in prose, no predicates"
        if archetype != "fomo_trader":   # FOMO's cap is the person's own me.max_buy_pct
            assert f"{spec.max_buy_pct_cash:.0f}%" in base, archetype
        assert set(on_disk[archetype]) == {t.name for t in subtypes_of(archetype)}, archetype
        for t in subtypes_of(archetype):
            assert homes.load_subtype(archetype, t.name).startswith("# Sub-type"), t.name


