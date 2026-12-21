"""The canonical JSON, the manifest, the two fingerprints and the chain root. Pure, free."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from uuid import UUID

import pytest

from app.anchors.hashing import (
    ManifestError,
    build_manifest,
    canonical_json,
    chain_root,
    full_hash,
    genesis_hashes,
    public_hash,
    run_object,
    sha256_hex,
)
from app.anchors.models import ZERO_ROOT, Anchor, AnchorCheck
from app.crowd.models import CrowdRunRecord

pytestmark = pytest.mark.free

RUN_ID = "0b6f1a52-6d0c-4c55-9d5e-0f3e8a4f5b11"
# Rows as Postgres' to_jsonb writes them.
A = {"id": "00000000-0000-0000-0000-000000000001", "cash_after": 100, "state": {"mood": "calm"}}
B = {"id": "00000000-0000-0000-0000-000000000002", "cash_after": 250.5, "state": {"mood": "tense"}}
ROWS = {"crowd_runs": [{"run_id": RUN_ID}], "persona_days": [A, B]}
COLUMNS = {"persona_days": ["state", "id", "cash_after"], "crowd_runs": ["run_id"]}


def _run(**over) -> CrowdRunRecord:
    base = {
        "run_id": UUID(RUN_ID), "population_id": "crowd-v3", "symbol": "BTCUSDT",
        "simulation_date": date(2026, 11, 14), "generated_at": datetime(2026, 11, 15, 0, 44, 47, 576722),
        "close": 95_000.5, "verdict": "bullish",
        "payload": {"market": {"rsi": 61.0, "tiny": 1e-07, "big": 1e22}, "note": "café"},
    }
    return CrowdRunRecord(**{**base, **over})


def _manifest(run: CrowdRunRecord | None = None) -> dict:
    return build_manifest(COLUMNS, run_object(run or _run()))


# ── canonical JSON ───────────────────────────────────────────────────────────

def test_canonical_json_sorts_keys_and_drops_whitespace():
    assert canonical_json({"b": 1, "a": [1, 2, {"d": None, "c": True}]}) == b'{"a":[1,2,{"c":true,"d":null}],"b":1}'


def test_canonical_json_writes_numbers_and_dates_one_way():
    value = {"float": 10.0, "small": 1e-07, "big": 1e22, "third": 0.1 + 0.2, "int": 10, "day": date(2026, 11, 14)}
    assert canonical_json(value).decode() == (
        '{"big":1e+22,"day":"2026-11-14","float":10.0,"int":10,"small":1e-07,"third":0.30000000000000004}'
    )


def test_canonical_json_keeps_non_ascii_as_utf8():
    assert canonical_json({"k": "café"}) == b'{"k":"caf\xc3\xa9"}'


def test_canonical_json_refuses_what_it_cannot_write():
    with pytest.raises(TypeError):
        canonical_json({"k": object()})
    with pytest.raises(ValueError):
        canonical_json({"k": float("nan")})


# ── the manifest ─────────────────────────────────────────────────────────────

def test_the_manifest_names_every_column_and_run_key_sorted():
    manifest = _manifest()
    assert manifest["spec"] == 1
    assert manifest["tables"] == {"crowd_runs": ["run_id"], "persona_days": ["cash_after", "id", "state"]}
    assert list(manifest["tables"]) == ["crowd_runs", "persona_days"]
    assert manifest["run_keys"] == sorted(CrowdRunRecord.model_fields)


# ── the public hash ──────────────────────────────────────────────────────────

def test_public_hash_is_recomputable_from_the_json_the_api_writes():
    """A third party holds only the API's JSON text of the run and the row's manifest."""
    run, manifest = _run(), _manifest()
    from_api = json.loads(run.model_dump_json())
    kept = {key: from_api[key] for key in manifest["run_keys"]}
    text = json.dumps(kept, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert public_hash(run_object(run), manifest) == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert public_hash(run_object(run), manifest) != public_hash(run_object(_run(verdict="bearish")), manifest)


def test_whole_float_wire_spelling_is_part_of_the_public_hash():
    """``0.0`` and ``0`` are different canonical JSON; a proxy that drops ``.0`` breaks verification."""
    run = _run(deposits_usd=0.0, payload={"fee_bps": 10.0, "market": {"rsi": 61.0}})
    manifest = _manifest(run)
    as_hashed = run_object(run)
    assert as_hashed["deposits_usd"] == 0.0 and isinstance(as_hashed["deposits_usd"], float)
    assert as_hashed["payload"]["fee_bps"] == 10.0 and isinstance(as_hashed["payload"]["fee_bps"], float)
    # What JSON.parse + JSON.stringify of the HTTP body would hand a verifier.
    mangled = json.loads(json.dumps(as_hashed))  # Python keeps floats; simulate the JS drop:
    mangled["deposits_usd"] = 0
    mangled["payload"] = {**mangled["payload"], "fee_bps": 10}
    assert isinstance(mangled["deposits_usd"], int) and isinstance(mangled["payload"]["fee_bps"], int)
    assert public_hash(as_hashed, manifest) != public_hash(mangled, manifest)
    assert '"deposits_usd":0.0' in run.model_dump_json()
    assert '"fee_bps":10.0' in run.model_dump_json()


def test_a_field_added_to_the_run_later_does_not_change_an_older_public_hash():
    class LaterRun(CrowdRunRecord):
        added_later: float = 0.0

    run, manifest = _run(), _manifest()
    later = LaterRun(**run.model_dump())
    assert "added_later" in run_object(later)
    assert public_hash(run_object(later), manifest) == public_hash(run_object(run), manifest)
    assert public_hash(run_object(later), _manifest(later)) != public_hash(run_object(run), manifest)


def test_a_run_field_that_is_gone_cannot_be_verified():
    gone = {k: v for k, v in run_object(_run()).items() if k != "verdict"}
    with pytest.raises(ManifestError, match="run field verdict no longer exists"):
        public_hash(gone, _manifest())


# ── the full hash ────────────────────────────────────────────────────────────

def test_full_hash_ignores_row_order_and_sees_every_value():
    manifest = _manifest()
    assert full_hash(ROWS, manifest) == full_hash({"persona_days": [B, A], "crowd_runs": [{"run_id": RUN_ID}]}, manifest)
    changed = {**A, "cash_after": 100.01}
    assert full_hash(ROWS, manifest) != full_hash({**ROWS, "persona_days": [changed, B]}, manifest)
    assert full_hash(ROWS, manifest) != full_hash({**ROWS, "persona_days": [A]}, manifest)          # a row removed
    assert full_hash(ROWS, manifest) != full_hash({**ROWS, "persona_days": [A, B, B]}, manifest)    # a row inserted


def test_a_column_or_a_table_added_later_does_not_change_an_older_full_hash():
    manifest = _manifest()
    wider = {"crowd_runs": [{"run_id": RUN_ID, "added_later": 1}],
             "persona_days": [{**A, "added_later": None}, {**B, "added_later": 7}],
             "a_new_table": [{"id": 1}]}
    assert full_hash(wider, manifest) == full_hash(ROWS, manifest)
    grown = build_manifest({**COLUMNS, "persona_days": [*COLUMNS["persona_days"], "added_later"]}, [])
    assert full_hash(wider, grown) != full_hash(ROWS, manifest)        # a day anchored after the change covers it


def test_a_column_or_a_table_that_is_gone_cannot_be_verified():
    manifest = _manifest()
    narrower = {**ROWS, "persona_days": [{k: v for k, v in A.items() if k != "cash_after"}]}
    with pytest.raises(ManifestError, match=r"column persona_days\.cash_after no longer exists"):
        full_hash(narrower, manifest)
    with pytest.raises(ManifestError, match="table persona_days no longer exists"):
        full_hash({"crowd_runs": ROWS["crowd_runs"]}, manifest)


# ── the chain ────────────────────────────────────────────────────────────────

def test_the_root_is_sha256_of_the_three_hashes_and_the_manifest_hash_joined_with_bars():
    public, full, manifest = "a" * 64, "b" * 64, _manifest()
    manifest_hash = hashlib.sha256(canonical_json(manifest)).hexdigest()
    expected = hashlib.sha256(f"{'0' * 64}|{public}|{full}|{manifest_hash}".encode()).hexdigest()
    assert chain_root(ZERO_ROOT, public, full, manifest) == expected
    other = {**manifest, "run_keys": manifest["run_keys"][:-1]}
    assert chain_root(ZERO_ROOT, public, full, other) != expected       # the recipe is part of the root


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
    assert not AnchorCheck(day=day, chain_ok=True, unverifiable="cannot verify: column x.y no longer exists").ok


def test_a_genesis_row_is_told_by_its_note():
    row = {"symbol": "BTCUSDT", "population_id": "crowd-v3", "day": date(2026, 11, 13), "public_hash": "a" * 64,
           "full_hash": "b" * 64, "prev_root": ZERO_ROOT, "root": "c" * 64, "manifest": _manifest()}
    assert Anchor(**row, note="genesis: covers the 41 day(s) stored before anchoring began").is_genesis
    assert not Anchor(**row).is_genesis
