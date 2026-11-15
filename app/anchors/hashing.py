"""The fingerprints of a stored crowd day, and the chain that links them. Pure.

Every hash is sha256, written as 64 lowercase hex characters, over **canonical JSON**:

* object keys sorted by code point, no whitespace (separators ``,`` and ``:``);
* UTF-8, with non-ASCII characters written as themselves, not as ``\\uXXXX``;
* integers as integers; floats as the shortest decimal text that reads back to the same
  double, always with a ``.`` or an exponent (``10.0``, ``0.1``, ``1e-07``): Python's
  ``repr``, which is what ``json.dumps`` writes. NaN and the infinities are the strings
  ``"NaN"``, ``"Infinity"``, ``"-Infinity"``;
* dates ``YYYY-MM-DD``; timestamps ``YYYY-MM-DDTHH:MM:SS.ffffff`` (always six digits, as
  stored: naive UTC); UUIDs lowercase with hyphens; decimals in plain notation as a string;
  bytes as lowercase hex.

In Python: ``json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)``
encoded as UTF-8, after the conversions above.

``public_hash`` is over the ``run`` object that ``GET /crowd/days/{symbol}/{day}`` (and
``/crowd/latest/{symbol}``) returns, parsed and written again as canonical JSON, so anyone
holding the API response can recompute it. ``full_hash`` is over the rows of the day as
the tables hold them.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.crowd.models import CrowdRunRecord


def _plain(value: Any) -> Any:
    """A stored value as the JSON value it is hashed as."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    if isinstance(value, datetime):          # before ``date``: a datetime is a date too
        return value.isoformat(timespec="microseconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    raise TypeError(f"no canonical JSON form for {type(value).__name__}")


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        _plain(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def public_hash(run: CrowdRunRecord) -> str:
    """The day's public row: the newest run stored for the day, as the API's ``run`` object.
    Taken from the JSON the API itself writes, so a value it prints as ``null`` is hashed as null."""
    return sha256_hex(json.loads(run.model_dump_json()))


def full_hash(rows: Mapping[str, Iterable[Mapping[str, Any]]]) -> str:
    """Everything stored for the day: ``{table name: [row, ...]}``, each row
    ``{column name: value}`` as the table holds it, the rows of a table ordered by their
    own canonical JSON bytes. Which tables and which rows: ``AnchorRepository.fetch_day_rows``."""
    return sha256_hex({table: sorted((_plain(r) for r in table_rows), key=canonical_json)
                       for table, table_rows in rows.items()})


def genesis_hashes(days: Iterable[tuple[date, str, str]]) -> tuple[str, str]:
    """The two hashes of a genesis row from ``(day, public_hash, full_hash)`` of every day it
    covers, oldest first: ``public_hash`` over the list of ``[day, public_hash]`` (recomputable
    from the API alone), ``full_hash`` over the list of ``[day, public_hash, full_hash]``."""
    ordered = sorted(days)
    return (sha256_hex([[d, public] for d, public, _ in ordered]),
            sha256_hex([[d, public, full] for d, public, full in ordered]))


def chain_root(prev_root: str, public: str, full: str) -> str:
    """sha256 of the three hex strings joined with ``|``; the first row's ``prev_root`` is 64 zeros."""
    return hashlib.sha256(f"{prev_root}|{public}|{full}".encode("ascii")).hexdigest()
