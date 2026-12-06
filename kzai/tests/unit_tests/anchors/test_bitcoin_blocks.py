"""The mined time of a Bitcoin block, from the public explorer (real network, no key)."""
from __future__ import annotations

from datetime import UTC, datetime

from app.infra.services import bitcoin_blocks
from app.infra.services.bitcoin_blocks import block_times


async def test_a_known_block_has_its_mined_time():
    # Block 978825 holds the proof of 4 Dec 2026; it was mined 5 Dec 2026, 02:27 UTC.
    times = await block_times([978825, None])
    assert set(times) == {978825}
    t = times[978825]
    assert t.tzinfo is UTC
    assert (t.year, t.month, t.day, t.hour, t.minute) == (2026, 12, 5, 2, 27)


async def test_a_height_is_asked_once_and_kept():
    await block_times([978825])
    assert 978825 in bitcoin_blocks._known
    before = bitcoin_blocks._known[978825]
    again = await block_times([978825, 978825])
    assert again == {978825: before}


async def test_a_height_that_does_not_exist_stays_unknown():
    times = await block_times([10**9])
    assert times == {}
    assert 10**9 not in bitcoin_blocks._known
    assert isinstance(datetime.now(UTC), datetime)
