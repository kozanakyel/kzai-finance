"""Seed namespaces: a renamed population keeps every seeded draw it ever made.

The attention draw, the evening group draw, the minted traits and wallets are all
``random.Random(f"{population_id}:...")``. The two populations were renamed on 2026-11-07;
seeding by the name they were minted under keeps who looks, who talks and what was minted
byte-identical, so a stored day still replays to the same numbers. Pure.
"""
from __future__ import annotations

LEGACY_SEED_NAMES: dict[str, str] = {"crowd-v1": "btc-v1", "crowd-v2": "btc-v2"}


def seed_namespace(population_id: str) -> str:
    """The string a population's seeded draws are keyed by."""
    return LEGACY_SEED_NAMES.get(population_id, population_id)


__all__ = ["LEGACY_SEED_NAMES", "seed_namespace"]
