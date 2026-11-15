"""OpenTimestamps: put a sha256 digest on Bitcoin through the free public calendars.

A calendar answers a submitted digest at once with a *pending* attestation: its promise
to commit the digest in a Bitcoin transaction. Hours later, when that transaction is in
a block, the same calendar hands out the rest of the path, down to the block header.
``stamp`` does the first, ``upgrade`` the second. Both return a standard detached
``.ots`` file for the digest, which the stock client reads (``ots info proof.ots``,
``ots verify -d <digest> proof.ots``). No wallet, no coins, no key.

``upgrade`` trusts a calendar that a block attests the digest only as far as the proof's
own arithmetic; checking the block header itself needs a Bitcoin node and is left to
whoever verifies the proof.

The library is synchronous (urllib): each request runs in a thread, and the requests of
one call run at the same time.
"""
from __future__ import annotations

import asyncio
from collections.abc import Iterator, Sequence

from opentimestamps.calendar import (
    DEFAULT_CALENDAR_WHITELIST,
    CommitmentNotFoundError,
    RemoteCalendar,
)
from opentimestamps.core.notary import (
    BitcoinBlockHeaderAttestation,
    PendingAttestation,
)
from opentimestamps.core.op import OpSHA256
from opentimestamps.core.serialize import (
    BytesDeserializationContext,
    BytesSerializationContext,
)
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp

from app.shared.logger import get_logger

# Three independent operators; one of them being down still leaves a merged proof.
CALENDARS: tuple[str, ...] = (
    "https://alice.btc.calendar.opentimestamps.org",
    "https://bob.btc.calendar.opentimestamps.org",
    "https://finney.calendar.eternitywall.com",
    "https://btc.calendar.catallaxy.com",
)
TIMEOUT_S = 15          # per request; a calendar that stalls is given up on, never waited out

logger = get_logger("opentimestamps")


def _to_bytes(timestamp: Timestamp) -> bytes:
    ctx = BytesSerializationContext()
    DetachedTimestampFile(OpSHA256(), timestamp).serialize(ctx)
    return ctx.getbytes()


def read_proof(proof: bytes) -> DetachedTimestampFile:
    """A stored ``.ots`` file, parsed. ``file_digest`` is the digest it timestamps."""
    return DetachedTimestampFile.deserialize(BytesDeserializationContext(proof))


def _walk(timestamp: Timestamp) -> Iterator[Timestamp]:
    yield timestamp
    for sub in timestamp.ops.values():
        yield from _walk(sub)


async def _call(fn, *args) -> Timestamp:
    # The socket timeout covers each read; wait_for covers the whole request.
    return await asyncio.wait_for(asyncio.to_thread(fn, *args, TIMEOUT_S), timeout=TIMEOUT_S + 5)


async def stamp(digest_hex: str, calendars: Sequence[str] = CALENDARS) -> bytes | None:
    """Submit a sha256 digest to every calendar at once and merge what they answer into
    one pending ``.ots`` file. None when no calendar answered; never raises."""
    digest = bytes.fromhex(digest_hex)
    answers = await asyncio.gather(
        *(_call(RemoteCalendar(url).submit, digest) for url in calendars), return_exceptions=True
    )
    timestamp = Timestamp(digest)
    answered = []
    for url, answer in zip(calendars, answers):
        if isinstance(answer, Timestamp):
            timestamp.merge(answer)
            answered.append(url)
        else:
            logger.warning("ots_submit_failed calendar=%s digest=%s: %r", url, digest_hex, answer)
    if not answered:
        return None
    logger.info("ots_stamped digest=%s calendars=%s", digest_hex, ",".join(answered))
    return _to_bytes(timestamp)


async def upgrade(proof: bytes) -> tuple[bytes, int | None]:
    """Ask each calendar named in a pending proof for the completed timestamp.

    Returns the proof with whatever the calendars added, and the height of the earliest
    Bitcoin block attesting it, or None while it is still pending. Asking again changes
    nothing: a proof with nothing new comes back byte for byte. Only the well-known public
    calendars are asked, as the stock client does, so a proof cannot point a request elsewhere.
    """
    detached = read_proof(proof)
    pending = [
        (sub, attestation.uri)
        for sub in _walk(detached.timestamp)
        for attestation in sub.attestations
        if isinstance(attestation, PendingAttestation) and attestation.uri in DEFAULT_CALENDAR_WHITELIST
    ]
    answers = await asyncio.gather(
        *(_call(RemoteCalendar(uri).get_timestamp, sub.msg) for sub, uri in pending), return_exceptions=True
    )
    for (sub, uri), answer in zip(pending, answers):
        if isinstance(answer, Timestamp):
            sub.merge(answer)
        elif not isinstance(answer, CommitmentNotFoundError):     # 404 = not in a block yet
            logger.warning("ots_upgrade_failed calendar=%s: %r", uri, answer)
    heights = [
        attestation.height for _, attestation in detached.timestamp.all_attestations()
        if isinstance(attestation, BitcoinBlockHeaderAttestation)
    ]
    return _to_bytes(detached.timestamp), (min(heights) if heights else None)
