"""The fingerprints of a stored crowd day, and the chain that links them. Pure.

Every hash is sha256, written as 64 lowercase hex characters, over **canonical JSON**:

* object keys sorted by code point, no whitespace (separators ``,`` and ``:``);
* UTF-8, with non-ASCII characters written as themselves, not as ``\\uXXXX``;
* numbers as Python's ``json`` module reads and writes them: one written without a
  fraction or exponent is an integer, any other a double, written back as the shortest
  text that reads to the same double (``0.1``, ``1e-07``);
* a date is ``"YYYY-MM-DD"``.

In Python: ``json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)``
encoded as UTF-8.

Every anchor row carries its **manifest**, the recipe it was hashed with::

    {"spec": 1, "tables": {"<table>": ["<column>", ...]}, "run_keys": ["<key>", ...]}

``public_hash``  the ``run`` object that ``GET /crowd/days/{symbol}/{day}`` (and
                 ``/crowd/latest/{symbol}``) returns, parsed, keeping only the top-level
                 keys in ``run_keys``. Anyone holding the API response can recompute it.
``full_hash``    ``{table: [row, ...]}`` for the tables in ``tables``: each row as
                 Postgres writes it with ``to_jsonb(row)`` (at its default
                 ``extra_float_digits``), keeping only the listed columns; the rows of a
                 table ordered by their own canonical JSON bytes.
``root``         sha256 of ``prev_root|public_hash|full_hash|manifest_hash``, where
                 ``manifest_hash`` is the hash of the manifest itself and the first
                 ``prev_root`` is 64 zeros.

A row is verified with its own manifest, never with today's schema: a table, a column or
a run field added later is not part of an older day. One that no longer exists cannot be
recomputed at all, which is a ``ManifestError``, not a changed day.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from app.crowd.models import CrowdRunRecord

MANIFEST_SPEC = 1


class ManifestError(ValueError):
    """Something a manifest names is gone, so the day cannot be hashed the way it was."""


def _default(value: Any) -> str:
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"no canonical JSON form for {type(value).__name__}")


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False, default=_default
    ).encode("utf-8")


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def run_object(run: CrowdRunRecord) -> dict[str, Any]:
    """A run as the API's ``run`` object: parsed from the JSON the API itself writes."""
    return json.loads(run.model_dump_json())


def build_manifest(columns: Mapping[str, Iterable[str]], run_keys: Iterable[str]) -> dict[str, Any]:
    """The recipe for the days hashed now: every column the tables have, every key the run object has."""
    return {
        "spec": MANIFEST_SPEC,
        "tables": {table: sorted(names) for table, names in sorted(columns.items())},
        "run_keys": sorted(run_keys),
    }


def _keep(source: Mapping[str, Any], keys: Iterable[str], what: str) -> dict[str, Any]:
    kept = {}
    for key in keys:
        if key not in source:
            raise ManifestError(f"{what}{key} no longer exists")
        kept[key] = source[key]
    return kept


def public_hash(run: Mapping[str, Any], manifest: Mapping[str, Any]) -> str:
    """The day's public row: the API's ``run`` object of the newest run stored for the day."""
    return sha256_hex(_keep(run, manifest["run_keys"], "run field "))


def full_hash(rows: Mapping[str, Iterable[Mapping[str, Any]]], manifest: Mapping[str, Any]) -> str:
    """Everything stored for the day: ``rows`` is ``{table: [to_jsonb(row), ...]}``.
    Which rows belong to a day: ``AnchorRepository.fetch_day_rows``."""
    hashed = {}
    for table, columns in manifest["tables"].items():
        if table not in rows:
            raise ManifestError(f"table {table} no longer exists")
        hashed[table] = sorted((_keep(row, columns, f"column {table}.") for row in rows[table]), key=canonical_json)
    return sha256_hex(hashed)


def genesis_hashes(days: Iterable[tuple[date, str, str]]) -> tuple[str, str]:
    """The two hashes of a genesis row from ``(day, public_hash, full_hash)`` of every day it
    covers, all hashed with the genesis row's manifest, oldest first: ``public_hash`` over
    the list of ``[day, public_hash]`` (recomputable from the API alone), ``full_hash`` over
    the list of ``[day, public_hash, full_hash]``."""
    ordered = sorted(days)
    return (sha256_hex([[d, public] for d, public, _ in ordered]),
            sha256_hex([[d, public, full] for d, public, full in ordered]))


def chain_root(prev_root: str, public: str, full: str, manifest: Mapping[str, Any]) -> str:
    """sha256 of ``prev_root|public_hash|full_hash|manifest_hash``, so the recipe a row was
    hashed with is as fixed as its hashes. The first row's ``prev_root`` is 64 zeros."""
    return hashlib.sha256(f"{prev_root}|{public}|{full}|{sha256_hex(manifest)}".encode("ascii")).hexdigest()
