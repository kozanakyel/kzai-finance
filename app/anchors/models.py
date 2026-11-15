"""Tamper evidence for the stored crowd days: one anchor per day, chained and timestamped.

An anchor fixes what a crowd day looked like when it was written. Its ``root`` commits
to the day's two fingerprints and to the root of the row before it, and that root is
timestamped on Bitcoin through OpenTimestamps. Changing, removing or inserting a day
afterwards breaks either a fingerprint or the chain.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

ZERO_ROOT = "0" * 64                 # ``prev_root`` of the first row of a chain
GENESIS_NOTE = "genesis"             # a genesis row's ``note`` starts with this word
PENDING, CONFIRMED = "pending", "confirmed"


class Anchor(BaseModel):
    """One row of ``anchors``. Append-only: the hashes and the manifest are never rewritten; only the
    proof fields move, from ``pending`` to ``confirmed``."""

    symbol: str
    population_id: str
    day: date                        # a genesis row carries the last day it covers
    public_hash: str
    full_hash: str
    prev_root: str
    root: str
    manifest: dict[str, Any]         # what was hashed: tables, their columns, the run object's keys
    created_at: datetime = Field(default_factory=datetime.utcnow)
    ots_proof: bytes | None = None            # the .ots file for ``root``; None until a calendar answered
    ots_status: str = PENDING
    ots_upgraded_at: datetime | None = None
    bitcoin_height: int | None = None         # block of the Bitcoin attestation, once confirmed
    note: str | None = None

    @property
    def is_genesis(self) -> bool:
        return (self.note or "").startswith(GENESIS_NOTE)


class AnchorCheck(BaseModel):
    """One row of the chain, verified. ``public_ok`` / ``full_ok`` are None when the day's
    hashes were not recomputed from the database. ``unverifiable`` says why they could not
    be: something the row's manifest names no longer exists. That is not a changed day."""

    day: date
    is_genesis: bool = False
    chain_ok: bool                   # prev_root is the row before's root; root follows from the hashes and manifest
    public_ok: bool | None = None
    full_ok: bool | None = None
    unverifiable: str | None = None

    @property
    def ok(self) -> bool:
        return (self.chain_ok and self.public_ok is not False and self.full_ok is not False
                and self.unverifiable is None)


__all__ = ["CONFIRMED", "GENESIS_NOTE", "PENDING", "ZERO_ROOT", "Anchor", "AnchorCheck"]
