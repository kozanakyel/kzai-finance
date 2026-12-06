"""When a Bitcoin block was mined, from a public block explorer (Esplora API).

An anchor's proof names the block that holds it by height; the time that block was
mined is what tells a reader how long before a day's outcome the day was sealed. A
block's time never changes, so each height is asked once per process and kept. A
height the explorer does not answer stays unknown and is asked again on the next call.
Nothing is written anywhere.
"""
from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import UTC, datetime

import httpx

from app.shared.logger import get_logger

logger = get_logger("bitcoin_blocks")

EXPLORER = "https://blockstream.info/api"
_TIMEOUT_S = 10.0
_AT_ONCE = 4

_known: dict[int, datetime] = {}


async def _block_time(client: httpx.AsyncClient, gate: asyncio.Semaphore, height: int) -> datetime:
    async with gate:
        found = await client.get(f"{EXPLORER}/block-height/{height}")
        found.raise_for_status()
        block = await client.get(f"{EXPLORER}/block/{found.text.strip()}")
        block.raise_for_status()
        return datetime.fromtimestamp(int(block.json()["timestamp"]), UTC)


async def block_times(heights: Iterable[int | None]) -> dict[int, datetime]:
    """The mined time (UTC) of each block height that could be looked up."""
    wanted = sorted({h for h in heights if h is not None})
    missing = [h for h in wanted if h not in _known]
    if missing:
        gate = asyncio.Semaphore(_AT_ONCE)
        async with httpx.AsyncClient(timeout=_TIMEOUT_S) as client:
            answers = await asyncio.gather(*(_block_time(client, gate, h) for h in missing), return_exceptions=True)
        for height, answer in zip(missing, answers, strict=True):
            if isinstance(answer, datetime):
                _known[height] = answer
            else:
                logger.warning("block %s: no time from the explorer (%r)", height, answer)
    return {h: _known[h] for h in wanted if h in _known}
