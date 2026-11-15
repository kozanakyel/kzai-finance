"""The canonical JSON, the two fingerprints and the chain root. Pure, free."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.anchors.hashing import (
    canonical_json,
    chain_root,
    full_hash,
    genesis_hashes,
    public_hash,
    sha256_hex,
)
from app.anchors.models import ZERO_ROOT, Anchor, AnchorCheck
from app.crowd.models import CrowdRunRecord

pytestmark = pytest.mark.free

RUN_ID = UUID("0b6f1a52-6d0c-4c55-9d5e-0f3e8a4f5b11")


def _run(**over) -> CrowdRunRecord:
    base = {
        "run_id": RUN_ID, "population_id": "crowd-v3", "symbol": "BTCUSDT", "simulation_date": date(2026, 11, 14),
        "generated_at": datetime(2026, 11, 15, 0, 44, 47, 576722), "close": 95_000.5, "verdict": "bullish",
        "payload": {"market": {"rsi": 61.0, "tiny": 1e-07, "big": 1e22}, "note": "café"},
    }
    return CrowdRunRecord(**{**base, **over})


def test_canonical_json_sorts_keys_and_drops_whitespace():
    assert canonical_json({"b": 1, "a": [1, 2, {"d": None, "c": True}]}) == b'{"a":[1,2,{"c":true,"d":null}],"b":1}'


def test_canonical_json_renders_numbers_dates_and_ids_one_way():
    value = {
        "float": 10.0, "small": 1e-07, "big": 1e22, "third": 0.1 + 0.2, "int": 10,
        "day": date(2026, 11, 14), "at": datetime(2026, 11, 15, 0, 44, 47), "id": RUN_ID,
        "decimal": Decimal("1.50"), "nan": float("nan"), "inf": float("-inf"), "bytes": b"\x00\xff",
    }
    assert canonical_json(value).decode() == (
        '{"at":"2026-11-15T00:44:47.000000","big":1e+22,"bytes":"00ff","day":"2026-11-14","decimal":"1.50",'
        '"float":10.0,"id":"0b6f1a52-6d0c-4c55-9d5e-0f3e8a4f5b11","inf":"-Infinity","int":10,"nan":"NaN",'
        '"small":1e-07,"third":0.30000000000000004}'
    )


def test_canonical_json_keeps_non_ascii_as_utf8():
    assert canonical_json({"k": "café"}) == b'{"k":"caf\xc3\xa9"}'


def test_canonical_json_refuses_what_it_cannot_render():
    with pytest.raises(TypeError):
        canonical_json({"k": object()})


def test_public_hash_is_recomputable_from_the_json_the_api_writes():
    """A third party holds only the API's JSON text of the run."""
    run = _run()
    from_api = json.loads(run.model_dump_json())
    text = json.dumps(from_api, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert public_hash(run) == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert public_hash(run) != public_hash(_run(verdict="bearish"))


def test_full_hash_ignores_row_order_and_sees_every_value():
    a = {"id": UUID(int=1), "cash_after": 100.0, "state": {"mood": "calm"}}
    b = {"id": UUID(int=2), "cash_after": 250.5, "state": {"mood": "tense"}}
    rows = {"crowd_runs": [{"run_id": RUN_ID}], "persona_days": [a, b]}
    assert full_hash(rows) == full_hash({"persona_days": [b, a], "crowd_runs": [{"run_id": RUN_ID}]})
    changed = {**a, "cash_after": 100.01}
    assert full_hash(rows) != full_hash({**rows, "persona_days": [changed, b]})
    assert full_hash(rows) != full_hash({**rows, "persona_days": [a]})                 # a row removed
    assert full_hash(rows) != full_hash({**rows, "persona_days": [a, b, b]})           # a row inserted


def test_chain_root_is_sha256_of_the_three_hex_strings_joined_with_a_bar():
    public, full = "a" * 64, "b" * 64
    assert chain_root(ZERO_ROOT, public, full) == hashlib.sha256(f"{'0' * 64}|{public}|{full}".encode()).hexdigest()


def test_genesis_hashes_cover_the_ordered_list_of_days():
    d1, d2 = (date(2026, 10, 4), "a" * 64, "b" * 64), (date(2026, 10, 5), "c" * 64, "d" * 64)
    public, full = genesis_hashes([d2, d1])
    assert public == sha256_hex([["2026-10-04", "a" * 64], ["2026-10-05", "c" * 64]])
    assert full == sha256_hex([["2026-10-04", "a" * 64, "b" * 64], ["2026-10-05", "c" * 64, "d" * 64]])
    assert genesis_hashes([d1]) != (public, full)


def test_a_check_fails_on_any_broken_part_and_passes_when_hashes_were_not_recomputed():
    day = date(2026, 11, 14)
    assert AnchorCheck(day=day, chain_ok=True).ok
    assert AnchorCheck(day=day, chain_ok=True, public_ok=True, full_ok=True).ok
    assert not AnchorCheck(day=day, chain_ok=False, public_ok=True, full_ok=True).ok
    assert not AnchorCheck(day=day, chain_ok=True, public_ok=True, full_ok=False).ok
    assert not AnchorCheck(day=day, chain_ok=True, public_ok=False, full_ok=True).ok


def test_a_genesis_row_is_told_by_its_note():
    row = {"symbol": "BTCUSDT", "population_id": "crowd-v3", "day": date(2026, 11, 13), "public_hash": "a" * 64,
           "full_hash": "b" * 64, "prev_root": ZERO_ROOT, "root": "c" * 64}
    assert Anchor(**row, note="genesis: covers the 41 day(s) stored before anchoring began").is_genesis
    assert not Anchor(**row).is_genesis
