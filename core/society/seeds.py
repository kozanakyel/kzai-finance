"""Seed namespaces: a renamed population keeps every seeded draw it ever made.

The attention draw, the evening group draw, the minted traits and wallets are all
``random.Random(f"{population_id}:...")``. ``btc-v1`` and ``btc-v2`` became ``crowd-v1``
and ``crowd-v2`` on 2026-11-07; seeding by the old name keeps who looks, who talks and
what was minted byte-identical. Pure.
"""
from __future__ import annotations

LEGACY_SEED_NAMES: dict[str, str] = {"crowd-v1": "btc-v1", "crowd-v2": "btc-v2"}


def seed_namespace(population_id: str) -> str:
    """The string a population's seeded draws are keyed by."""
    return LEGACY_SEED_NAMES.get(population_id, population_id)


__all__ = ["LEGACY_SEED_NAMES", "seed_namespace"]
