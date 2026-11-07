"""``persona.yaml`` may nest the BTC stake under ``arena: btc:`` (plan 020 stage A) — free tier."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from ai.crowd import population as homes
from ai.society.population import PERSONAS_ROOT
from core.crowd.models import Persona
from core.crowd.spec import PersonaSpec

POP, CODE = "crowd-v2", "CAUT-04"


def _flat() -> dict:
    path = PERSONAS_ROOT / POP / CODE / "persona.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _nested(flat: dict) -> dict:
    stake = {k: flat[k] for k in homes.ARENA_FIELDS if k in flat}
    rest = {k: v for k, v in flat.items() if k not in stake}
    return {**rest, "arena": {"btc": stake}}


def test_flat_and_nested_shapes_give_the_same_spec() -> None:
    flat = _flat()
    nested = _nested(flat)
    assert "wallet" not in nested and "wallet" in nested["arena"]["btc"]
    a = PersonaSpec.model_validate(homes.hoist_arena(flat))
    b = PersonaSpec.model_validate(homes.hoist_arena(nested))
    assert a == b
    assert a == homes.load_home(POP, CODE).spec
    assert "arena" not in homes.spec_to_yaml(b), "the writer keeps the flat shape"


def test_a_nested_folder_loads_like_the_flat_one(tmp_path: Path) -> None:
    folder = tmp_path / POP / CODE
    folder.mkdir(parents=True)
    (folder / "persona.yaml").write_text(yaml.safe_dump(_nested(_flat()), sort_keys=False), encoding="utf-8")
    assert homes.load_home(POP, CODE, tmp_path).spec == homes.load_home(POP, CODE).spec


def test_a_key_in_both_places_is_refused() -> None:
    flat = _flat()
    both = {**flat, "arena": {"btc": {"wallet": flat["wallet"]}}}
    with pytest.raises(ValueError, match="'wallet'"):
        homes.hoist_arena(both)
    with pytest.raises(ValueError, match="outside the stake"):
        homes.hoist_arena({**flat, "arena": {"btc": {"backstory": "x"}}})


def test_persona_round_trips_through_its_dump() -> None:
    p = homes.home_to_persona(homes.load_home(POP, CODE), "BTCUSDT")
    assert Persona(**p.model_dump()) == p
    assert Persona.model_validate(p.model_dump(mode="json")) == p
