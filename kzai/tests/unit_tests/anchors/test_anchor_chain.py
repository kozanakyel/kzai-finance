"""The anchor step, the chain and the verifier on the real stored days. db tier, rolled back.

No calendar is reached here (``NO_CALENDARS`` refuses the connection), so the rows are
written without a proof; ``test_opentimestamps.py`` covers the real calendars.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

import pytest
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation
from opentimestamps.core.op import OpSHA256
from opentimestamps.core.serialize import BytesSerializationContext
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp
from sqlalchemy import text

from app.anchors.hashing import chain_root, public_hash, run_object
from app.anchors.models import CONFIRMED, PENDING, ZERO_ROOT
from app.anchors.service import anchor_day, upgrade_pending, verify_chain
from tests.unit_tests.anchors.conftest import NO_CALENDARS, POP, SYM

pytestmark = pytest.mark.db

CROWD = {"p": POP, "s": SYM}


async def _dump(store) -> list[dict]:
    return [a.model_dump() for a in await store.fetch_anchors(POP, SYM)]


async def _set_cash(store, day: date, value: float | None = None) -> float:
    """Change one stored number of one person's row of ``day`` (or put ``value`` back).
    Returns what the column held before."""
    row = (await store.connection.execute(text(
        "select id, cash_after from persona_days where population_id = :p and symbol = :s "
        "and simulation_date = :d order by persona_code limit 1"), {**CROWD, "d": day})).one()
    await store.connection.execute(text("update persona_days set cash_after = :v where id = :id"),
                                   {"v": row.cash_after + 1.0 if value is None else value, "id": row.id})
    return row.cash_after


# ── the anchor step ──────────────────────────────────────────────────────────

async def test_the_first_run_writes_a_genesis_row_then_the_day(anchor_store, stored_days):
    last, before = stored_days[-1], stored_days[:-1]
    written = await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    assert [a.model_dump() for a in written] == await _dump(anchor_store)
    genesis, today = written

    assert genesis.is_genesis and genesis.day == before[-1] and genesis.prev_root == ZERO_ROOT
    assert f"covers the {len(before)} day(s)" in genesis.note and f"{before[0]} to {before[-1]}" in genesis.note
    assert not today.is_genesis and today.day == last and today.note is None
    assert today.prev_root == genesis.root
    newest = max(await anchor_store.fetch_crowd_runs(POP, SYM, last, last), key=lambda r: r.generated_at)
    assert today.public_hash == public_hash(run_object(newest), today.manifest)
    assert genesis.manifest == today.manifest and today.manifest["spec"] == 1
    assert today.manifest["run_keys"] == sorted(run_object(newest))
    assert set(today.manifest["tables"]) == {
        "crowd_runs", "crowd_run_audits", "persona_days", "persona_messages", "persona_wakes", "persona_tool_calls",
        "persona_beliefs", "persona_relations", "persona_stop_views", "person_memories", "society_memories",
    }
    assert "cash_after" in today.manifest["tables"]["persona_days"]
    for a in written:
        assert a.root == chain_root(a.prev_root, a.public_hash, a.full_hash, a.manifest)
        assert a.ots_proof is None and a.ots_status == PENDING and a.bitcoin_height is None


async def test_a_second_run_the_same_night_changes_nothing(anchor_store, stored_days):
    await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    first = await _dump(anchor_store)
    assert await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS) == []
    assert await _dump(anchor_store) == first


async def test_a_missed_night_is_caught_up_in_order(anchor_store, stored_days):
    await anchor_day(anchor_store, SYM, POP, stored_days[-3], NO_CALENDARS)
    written = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    assert [a.day for a in written] == stored_days[-2:] and not any(a.is_genesis for a in written)
    chain = await anchor_store.fetch_anchors(POP, SYM)
    assert [a.day for a in chain] == stored_days[-4:]
    assert [a.prev_root for a in chain] == [ZERO_ROOT] + [a.root for a in chain[:-1]]
    assert all(c.ok for c in await verify_chain(anchor_store, SYM, POP))


async def test_no_day_is_inserted_behind_the_end_of_the_chain(anchor_store, stored_days):
    await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    first = await _dump(anchor_store)
    assert await anchor_day(anchor_store, SYM, POP, stored_days[-3], NO_CALENDARS) == []
    assert await _dump(anchor_store) == first


async def test_a_stored_row_keeps_its_hashes_and_only_the_proof_fields_move(anchor_store, stored_days):
    _, today = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    forged = today.model_copy(update={"public_hash": "f" * 64, "root": "e" * 64, "note": "rewritten"})
    await anchor_store.append_anchors([forged])
    await anchor_store.set_anchor_proof(forged.model_copy(update={"ots_proof": b"proof", "bitcoin_height": 1}))
    stored = (await anchor_store.fetch_anchors(POP, SYM))[-1]
    assert stored == today.model_copy(update={"ots_proof": b"proof", "bitcoin_height": 1})


async def test_a_proof_with_a_bitcoin_attestation_confirms_its_row_once(anchor_store, stored_days):
    """A real attestation exists only hours after stamping, so this proof is built by hand:
    a well-formed .ots file for the row's root that carries a Bitcoin block-header attestation."""
    genesis, today = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    timestamp = Timestamp(bytes.fromhex(today.root))
    timestamp.attestations.add(BitcoinBlockHeaderAttestation(871_234))
    ctx = BytesSerializationContext()
    DetachedTimestampFile(OpSHA256(), timestamp).serialize(ctx)
    await anchor_store.set_anchor_proof(today.model_copy(update={"ots_proof": ctx.getbytes()}))

    changed = await upgrade_pending(anchor_store, SYM, POP, NO_CALENDARS)
    assert [a.day for a in changed] == [today.day]          # the genesis row still has no proof: no calendar
    stored_genesis, stored = await anchor_store.fetch_anchors(POP, SYM)
    assert stored_genesis == genesis
    assert stored.ots_status == CONFIRMED and stored.bitcoin_height == 871_234 and stored.ots_upgraded_at
    assert stored.ots_proof == ctx.getbytes()
    assert stored.model_copy(update={"ots_proof": None, "ots_status": PENDING, "bitcoin_height": None,
                                     "ots_upgraded_at": None}) == today

    assert await upgrade_pending(anchor_store, SYM, POP, NO_CALENDARS) == []
    assert (await anchor_store.fetch_anchors(POP, SYM))[-1] == stored


# ── the verifier ─────────────────────────────────────────────────────────────

async def test_verify_passes_and_a_changed_value_fails_only_its_day(anchor_store, stored_days):
    last, genesis_day = stored_days[-1], stored_days[-2]
    await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    checks = await verify_chain(anchor_store, SYM, POP)
    assert [(c.day, c.is_genesis) for c in checks] == [(genesis_day, True), (last, False)]
    assert all(c.chain_ok and c.public_ok and c.full_ok for c in checks)

    original = await _set_cash(anchor_store, last)
    checks = {c.day: c for c in await verify_chain(anchor_store, SYM, POP)}
    assert checks[last].full_ok is False and not checks[last].ok
    assert checks[last].public_ok and checks[last].chain_ok          # the run row and the chain are untouched
    assert checks[genesis_day].ok
    only = {c.day: c for c in await verify_chain(anchor_store, SYM, POP, last)}
    assert only[last].full_ok is False and only[genesis_day].full_ok is None and only[genesis_day].ok

    await _set_cash(anchor_store, last, original)
    assert all(c.ok for c in await verify_chain(anchor_store, SYM, POP))


async def test_a_change_in_a_day_before_anchoring_began_fails_the_genesis_row(anchor_store, stored_days):
    last, genesis_day, first = stored_days[-1], stored_days[-2], stored_days[0]
    await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    await _set_cash(anchor_store, first)
    checks = {c.day: c for c in await verify_chain(anchor_store, SYM, POP, first)}
    assert checks[genesis_day].full_ok is False and checks[genesis_day].public_ok
    assert checks[last].full_ok is None and checks[last].ok          # not recomputed: only the row covering `first`


async def test_a_changed_run_fails_both_hashes_of_its_day(anchor_store, stored_days):
    last = stored_days[-1]
    await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    await anchor_store.connection.execute(text(
        "update crowd_runs set verdict = 'changed' where population_id = :p and symbol = :s "
        "and simulation_date = :d"), {**CROWD, "d": last})
    check = (await verify_chain(anchor_store, SYM, POP, last))[-1]
    assert check.public_ok is False and check.full_ok is False and check.chain_ok


async def test_a_removed_day_fails_its_row(anchor_store, stored_days):
    last = stored_days[-1]
    await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    await anchor_store.connection.execute(text(
        "delete from crowd_runs where population_id = :p and symbol = :s and simulation_date = :d"),
        {**CROWD, "d": last})
    check = (await verify_chain(anchor_store, SYM, POP))[-1]
    assert check.public_ok is False and check.full_ok is False


async def test_a_row_rewritten_to_match_changed_data_breaks_the_next_link(anchor_store, stored_days):
    genesis, today = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    forged_root = chain_root(genesis.prev_root, genesis.public_hash, "f" * 64, genesis.manifest)
    await anchor_store.connection.execute(text(
        "update anchors set full_hash = :f, root = :r where population_id = :p and symbol = :s and day = :d"),
        {**CROWD, "d": genesis.day, "f": "f" * 64, "r": forged_root})
    first, second = await verify_chain(anchor_store, SYM, POP, today.day)
    assert first.chain_ok            # consistent with itself
    assert second.chain_ok is False and not second.ok


# ── the manifest: an old day survives a schema change ────────────────────────

async def test_a_column_added_later_leaves_an_anchored_day_verifiable(anchor_store, stored_days):
    last = stored_days[-1]
    _, today = await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    await anchor_store.connection.execute(text("alter table persona_days add column zz_test int"))
    await anchor_store.connection.execute(text(
        "update persona_days set zz_test = 7 where population_id = :p and symbol = :s"), CROWD)

    rows = await anchor_store.fetch_day_rows(POP, SYM, last)
    assert {r["zz_test"] for r in rows["persona_days"]} == {7}          # the new column is read...
    assert "zz_test" not in today.manifest["tables"]["persona_days"]    # ...and is not part of the old day
    checks = await verify_chain(anchor_store, SYM, POP)
    assert len(checks) == 2 and all(c.ok and c.public_ok and c.full_ok for c in checks)

    # The old columns are still watched, and a chain started after the change covers the new one.
    await _set_cash(anchor_store, last)
    assert (await verify_chain(anchor_store, SYM, POP, last))[-1].full_ok is False
    assert "zz_test" in (await anchor_store.fetch_day_columns())["persona_days"]


async def test_a_dropped_column_is_reported_as_unverifiable_not_as_a_changed_day(anchor_store, stored_days):
    await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    await anchor_store.connection.execute(text("alter table persona_days drop column latency_s"))
    for check in await verify_chain(anchor_store, SYM, POP):
        assert check.unverifiable == "cannot verify: column persona_days.latency_s no longer exists"
        assert check.chain_ok and check.public_ok is None and check.full_ok is None and not check.ok


async def test_a_rewritten_manifest_breaks_the_root(anchor_store, stored_days):
    _, today = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    await anchor_store.connection.execute(text(
        "update anchors set manifest = manifest #- '{tables,persona_days}' "
        "where population_id = :p and symbol = :s and day = :d"), {**CROWD, "d": today.day})
    check = (await verify_chain(anchor_store, SYM, POP, today.day))[-1]
    assert check.chain_ok is False and not check.ok


# ── the API ──────────────────────────────────────────────────────────────────

def _third_party_hash(value) -> str:
    """What someone holding only the API's JSON can compute, with nothing from this codebase."""
    text_ = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text_.encode("utf-8")).hexdigest()


async def test_the_api_lists_the_chain_and_needs_the_key(anchor_store, stored_days, api):
    written = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    assert (await api.get(f"/anchors/{SYM}", headers={"Authorization": "Bearer wrong"})).status_code == 401
    assert (await api.get("/anchors/NOPEUSDT")).status_code == 404

    response = await api.get(f"/anchors/{SYM}", params={"population": POP})
    assert response.status_code == 200 and response.headers["cache-control"].startswith("private")
    body = response.json()
    assert body["population"] == POP and body["symbol"] == SYM
    assert [set(row) for row in body["anchors"]] == [{
        "day", "public_hash", "full_hash", "prev_root", "root", "manifest", "ots_status", "bitcoin_height",
        "created_at", "note",
    }] * 2
    for row, anchor in zip(body["anchors"], written):
        assert row["day"] == str(anchor.day) and row["root"] == anchor.root and row["ots_status"] == PENDING
        assert row["root"] == hashlib.sha256(
            f"{row['prev_root']}|{row['public_hash']}|{row['full_hash']}|{_third_party_hash(row['manifest'])}".encode()
        ).hexdigest()
        assert row["manifest"] == anchor.manifest
    assert body["anchors"][0]["note"].startswith("genesis") and body["anchors"][1]["note"] is None


async def test_public_hashes_are_recomputable_from_the_api_alone(anchor_store, stored_days, api):
    await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    genesis, today = (await api.get(f"/anchors/{SYM}", params={"population": POP})).json()["anchors"]

    def public_hash_of(run: dict, row: dict) -> str:
        """Keep the run keys the row's manifest names; a key the API grew since is not part of the day."""
        run = {**run, "zz_added_later": 1}
        return _third_party_hash({key: run[key] for key in row["manifest"]["run_keys"]})

    public = {}
    for day in stored_days:
        response = await api.get(f"/crowd/days/{SYM}/{day}", params={"population": POP})
        assert response.status_code == 200
        raw, run = response.text, response.json()["run"]
        # Wire spelling must match what run_object()/model_dump_json hashes: whole
        # floats keep a fraction (``0.0``, ``10.0``), top-level and inside payload.
        # A proxy that JSON.parse+stringify's the body would emit ``0`` / ``10`` and
        # break every sealed day's public_hash for an external verifier.
        if isinstance(run.get("deposits_usd"), (int, float)) and float(run["deposits_usd"]) == 0.0:
            assert '"deposits_usd":0.0' in raw
        fee = (run.get("payload") or {}).get("fee_bps")
        if isinstance(fee, (int, float)) and float(fee) == 10.0:
            assert '"fee_bps":10.0' in raw
        public[day] = public_hash_of(run, today if day == stored_days[-1] else genesis)
    assert today["public_hash"] == public[stored_days[-1]]
    assert genesis["public_hash"] == _third_party_hash([[str(d), public[d]] for d in stored_days[:-1]])
    latest = (await api.get(f"/crowd/latest/{SYM}", params={"population": POP})).json()["run"]
    assert public_hash_of(latest, today) == today["public_hash"]


async def test_a_day_without_a_proof_is_a_404(anchor_store, stored_days, api):
    await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    for day in (stored_days[-1], stored_days[0]):                    # a row with no proof yet; no row at all
        response = await api.get(f"/anchors/{SYM}/{day}/proof", params={"population": POP})
        assert response.status_code == 404 and "no proof stored" in response.json()["detail"]


# ── the command ──────────────────────────────────────────────────────────────

async def test_the_command_verifies_the_chain_and_names_a_changed_day(anchor_store, stored_days, capsys):
    import main

    last = stored_days[-1]
    args = main.build_parser().parse_args(["anchor", "verify", "--symbol", SYM, "--population", POP])
    assert await main.handle_anchor_command(args, anchor_store) == 1          # no chain yet: nothing verified
    await anchor_day(anchor_store, SYM, POP, last, NO_CALENDARS)
    assert await main.handle_anchor_command(args, anchor_store) == 0
    assert "OK: 2 row(s) chained, 2 recomputed" in capsys.readouterr().out

    await _set_cash(anchor_store, last)
    assert await main.handle_anchor_command(args, anchor_store) == 1
    assert f"FAILED: {last}" in capsys.readouterr().out
