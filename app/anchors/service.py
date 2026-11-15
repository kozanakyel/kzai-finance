"""The nightly anchor step, the proof upgrade and the verifier.

``anchor_day`` runs right after a crowd day is stored, before the next day's price is
known: it fingerprints the day, chains it to the row before and submits the root to the
OpenTimestamps calendars. ``upgrade_pending`` collects the Bitcoin attestation hours
later. ``verify_chain`` recomputes the fingerprints from the database and walks the chain.

The chain of a crowd is ordered by day and only ever grows at its end. The first time
the step runs for a crowd, the days stored before it cannot be proven one by one any
more: one genesis row covers them all, and the daily rows start after it.

Every row records its manifest (which tables, columns and run fields were hashed) and is
verified with it, so the schema may grow without breaking the days already anchored.
"""
from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from app.anchors.hashing import (
    ManifestError,
    build_manifest,
    chain_root,
    full_hash,
    genesis_hashes,
    public_hash,
    run_object,
)
from app.anchors.models import (
    CONFIRMED,
    GENESIS_NOTE,
    PENDING,
    ZERO_ROOT,
    Anchor,
    AnchorCheck,
)
from app.anchors.ports import IAnchorStore
from app.crowd.models import CrowdRunRecord
from app.infra.services.opentimestamps_service import CALENDARS, stamp, upgrade
from app.shared.logger import get_logger

logger = get_logger("anchors")

DayHashes = tuple[date, str, str]            # day, public_hash, full_hash


async def _newest_runs(
    store: IAnchorStore, population_id: str, symbol: str, start: date, end: date
) -> list[CrowdRunRecord]:
    """The run the API shows for each stored day in the range (the newest one), oldest day first."""
    runs = await store.fetch_crowd_runs(population_id, symbol, start, end)
    newest = {r.simulation_date: r for r in sorted(runs, key=lambda r: r.generated_at)}
    return [newest[day] for day in sorted(newest)]


async def _day_hashes(store: IAnchorStore, run: CrowdRunRecord, manifest: Mapping[str, Any]) -> DayHashes:
    rows = await store.fetch_day_rows(run.population_id, run.symbol, run.simulation_date)
    return run.simulation_date, public_hash(run_object(run), manifest), full_hash(rows, manifest)


def _genesis_note(covered: list[DayHashes]) -> str:
    return (
        f"{GENESIS_NOTE}: covers the {len(covered)} day(s) stored before anchoring began, "
        f"{covered[0][0]} to {covered[-1][0]}; they cannot be proven day by day. full_hash is the hash of "
        "the ordered list of each covered day's [day, public_hash, full_hash], public_hash of [day, public_hash], "
        "every day hashed with this row's manifest."
    )


async def anchor_day(
    store: IAnchorStore, symbol: str, population_id: str, day: date, calendars: Sequence[str] = CALENDARS
) -> list[Anchor]:
    """Anchor every stored day after the end of the chain, up to ``day``. Returns the rows written.

    Idempotent: a day that has its row (or lies before the end of the chain) writes
    nothing. On an empty chain the days before the newest one go into the genesis row.
    The rows written now share one manifest, taken from the schema and the run object as
    they are now. A row is written even when no calendar answered; ``upgrade_pending``,
    which runs first here, stamps it on a later night.
    """
    await upgrade_pending(store, symbol, population_id, calendars)
    chain = await store.fetch_anchors(population_id, symbol)
    head = chain[-1] if chain else None
    start = head.day + timedelta(days=1) if head else date.min
    runs = await _newest_runs(store, population_id, symbol, start, day) if start <= day else []
    if not runs:
        logger.info("anchor_nothing_new symbol=%s population=%s day=%s chain_end=%s",
                    symbol, population_id, day, head.day if head else None)
        return []

    manifest = build_manifest(await store.fetch_day_columns(), run_object(runs[-1]))
    days = list(await asyncio.gather(*(_day_hashes(store, run, manifest) for run in runs)))
    entries: list[tuple[date, str, str, str | None]] = [(*hashes, None) for hashes in days]
    if head is None and len(days) > 1:
        covered = days[:-1]
        entries = [(covered[-1][0], *genesis_hashes(covered), _genesis_note(covered)), (*days[-1], None)]

    anchors: list[Anchor] = []
    prev_root = head.root if head else ZERO_ROOT
    for row_day, public, full, note in entries:
        root = chain_root(prev_root, public, full, manifest)
        anchors.append(Anchor(symbol=symbol, population_id=population_id, day=row_day, public_hash=public,
                              full_hash=full, prev_root=prev_root, root=root, manifest=manifest, note=note))
        prev_root = root

    proofs = await asyncio.gather(*(stamp(a.root, calendars) for a in anchors))
    anchors = [a.model_copy(update={"ots_proof": proof}) for a, proof in zip(anchors, proofs)]
    await store.append_anchors(anchors)
    for a in anchors:
        logger.info("anchor_written symbol=%s population=%s day=%s%s root=%s proof=%s", symbol, population_id,
                    a.day, " (genesis)" if a.is_genesis else "", a.root,
                    f"{len(a.ots_proof)} bytes, pending" if a.ots_proof else "none, no calendar answered")
    return anchors


async def upgrade_pending(
    store: IAnchorStore, symbol: str, population_id: str, calendars: Sequence[str] = CALENDARS
) -> list[Anchor]:
    """Ask the calendars about every pending row of the chain. Returns the rows that changed.

    A row without a proof is stamped; a row with a pending proof becomes ``confirmed``
    once a Bitcoin block-header attestation is in it. Safe to run any number of times:
    a confirmed row is never asked about again, and only the proof fields are written.
    """
    waiting = [a for a in await store.fetch_anchors(population_id, symbol) if a.ots_status == PENDING]

    async def one(anchor: Anchor) -> Anchor | None:
        if anchor.ots_proof is None:
            proof = await stamp(anchor.root, calendars)
            return anchor.model_copy(update={"ots_proof": proof}) if proof else None
        proof, height = await upgrade(anchor.ots_proof)
        if height is not None:
            now = datetime.now(UTC).replace(tzinfo=None)      # naive UTC, like every stored timestamp
            return anchor.model_copy(update={"ots_proof": proof, "ots_status": CONFIRMED,
                                             "bitcoin_height": height, "ots_upgraded_at": now})
        return anchor.model_copy(update={"ots_proof": proof}) if proof != anchor.ots_proof else None

    results = await asyncio.gather(*(one(a) for a in waiting), return_exceptions=True)
    changed: list[Anchor] = []
    for anchor, result in zip(waiting, results):
        if isinstance(result, BaseException):
            logger.warning("anchor_upgrade_failed symbol=%s population=%s day=%s: %r",
                           symbol, population_id, anchor.day, result)
        elif result is not None:
            changed.append(result)
    await asyncio.gather(*(store.set_anchor_proof(a) for a in changed))
    for a in changed:
        logger.info("anchor_proof symbol=%s population=%s day=%s status=%s bitcoin_height=%s",
                    symbol, population_id, a.day, a.ots_status, a.bitcoin_height)
    return changed


async def _recheck(store: IAnchorStore, anchor: Anchor) -> tuple[bool | None, bool | None, str | None]:
    """Hash what the database holds now with the row's own manifest and compare:
    (public_ok, full_ok, why it cannot be verified). A day whose run is gone matches nothing."""
    start = date.min if anchor.is_genesis else anchor.day
    runs = await _newest_runs(store, anchor.population_id, anchor.symbol, start, anchor.day)
    try:
        days = list(await asyncio.gather(*(_day_hashes(store, run, anchor.manifest) for run in runs)))
    except ManifestError as exc:
        return None, None, f"cannot verify: {exc}"
    if not days:
        return False, False, None
    public, full = genesis_hashes(days) if anchor.is_genesis else days[0][1:]
    return public == anchor.public_hash, full == anchor.full_hash, None


async def verify_chain(
    store: IAnchorStore, symbol: str, population_id: str, day: date | None = None
) -> list[AnchorCheck]:
    """Walk the whole chain, oldest first, and check every link and every root.

    The stored days are fingerprinted again and compared with their rows: every row, or
    with ``day`` only the row that covers that day (its own, or the genesis row for a day
    stored before anchoring began).
    """
    chain = await store.fetch_anchors(population_id, symbol)
    recompute = chain
    if day is not None:
        recompute = [a for a in chain if a.day == day] or [
            a for a in chain[:1] if a.is_genesis and day <= a.day
        ]
    rechecked = dict(zip(
        (a.day for a in recompute), await asyncio.gather(*(_recheck(store, a) for a in recompute))
    ))

    checks: list[AnchorCheck] = []
    prev_root = ZERO_ROOT
    for a in chain:
        public_ok, full_ok, unverifiable = rechecked.get(a.day, (None, None, None))
        checks.append(AnchorCheck(
            day=a.day, is_genesis=a.is_genesis,
            chain_ok=(a.prev_root == prev_root
                      and a.root == chain_root(a.prev_root, a.public_hash, a.full_hash, a.manifest)),
            public_ok=public_ok, full_ok=full_ok, unverifiable=unverifiable,
        ))
        prev_root = a.root
    return checks
