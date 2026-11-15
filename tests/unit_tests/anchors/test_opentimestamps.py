"""The real OpenTimestamps calendars. network tier (free, needs internet); the tests that
anchor stored days also need the database and roll back.

A fresh proof is pending by nature: the Bitcoin attestation exists hours later, so
``confirmed`` cannot be reached inside a test.
"""
from __future__ import annotations

import os

import pytest
from opentimestamps.core.notary import PendingAttestation

from app.anchors.models import PENDING
from app.anchors.service import anchor_day, upgrade_pending, verify_chain
from app.infra.services.opentimestamps_service import (
    CALENDARS,
    read_proof,
    stamp,
    upgrade,
)
from tests.unit_tests.anchors.conftest import NO_CALENDARS, POP, SYM

pytestmark = pytest.mark.network


def _pending_calendars(proof: bytes) -> set[str]:
    return {a.uri for _, a in read_proof(proof).timestamp.all_attestations() if isinstance(a, PendingAttestation)}


async def test_a_digest_is_stamped_by_several_calendars_into_one_ots_file():
    digest = os.urandom(32).hex()
    proof = await stamp(digest)
    assert proof is not None
    assert read_proof(proof).file_digest.hex() == digest
    answered = _pending_calendars(proof)
    assert len(answered) >= 2 and answered <= set(CALENDARS)

    # Minutes old: nothing to upgrade yet, and asking changes nothing, however often.
    for _ in range(2):
        assert await upgrade(proof) == (proof, None)


async def test_unreachable_calendars_give_no_proof_and_do_not_raise():
    assert await stamp(os.urandom(32).hex(), NO_CALENDARS) is None


async def test_the_anchor_step_stores_a_pending_proof_for_each_root(anchor_store, stored_days):
    written = await anchor_day(anchor_store, SYM, POP, stored_days[-1])
    assert len(written) == 2
    for a in written:
        assert a.ots_status == PENDING and a.bitcoin_height is None
        assert read_proof(a.ots_proof).file_digest.hex() == a.root
        assert len(_pending_calendars(a.ots_proof)) >= 2
    stored = await anchor_store.fetch_anchors(POP, SYM)
    assert [a.ots_proof for a in stored] == [a.ots_proof for a in written]

    # The same night again: the upgrade asks the calendars, finds nothing new, writes nothing.
    assert await anchor_day(anchor_store, SYM, POP, stored_days[-1]) == []
    assert await upgrade_pending(anchor_store, SYM, POP) == []
    assert await anchor_store.fetch_anchors(POP, SYM) == stored
    assert all(c.ok for c in await verify_chain(anchor_store, SYM, POP, stored_days[-1]))


async def test_a_row_written_without_a_proof_is_stamped_by_a_later_run(anchor_store, stored_days):
    written = await anchor_day(anchor_store, SYM, POP, stored_days[-1], NO_CALENDARS)
    assert [a.ots_proof for a in written] == [None, None]

    assert await anchor_day(anchor_store, SYM, POP, stored_days[-1]) == []      # nothing new to anchor
    stored = await anchor_store.fetch_anchors(POP, SYM)
    for before, after in zip(written, stored):
        assert read_proof(after.ots_proof).file_digest.hex() == before.root
        assert after.model_copy(update={"ots_proof": None}) == before            # only the proof moved


async def test_the_api_serves_the_stored_ots_file(anchor_store, stored_days, api):
    today = (await anchor_day(anchor_store, SYM, POP, stored_days[-1]))[-1]
    response = await api.get(f"/anchors/{SYM}/{today.day}/proof", params={"population": POP})
    assert response.status_code == 200 and response.headers["content-type"] == "application/octet-stream"
    assert response.content == today.ots_proof
    assert read_proof(response.content).file_digest.hex() == today.root
