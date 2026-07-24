"""Replication batch API tests (plan 006 D6). Zero LLM, zero network."""
from __future__ import annotations

from ai.engine.parameters import EngineParams
from ai.engine.population_engine import replicate, run


def test_replicate_length_matches_seeds():
    results = replicate(EngineParams(), seeds=[1, 2, 3], steps=50)
    assert len(results) == 3
    assert [r.seed for r in results] == [1, 2, 3]


def test_replicate_elements_match_individual_runs():
    seeds = [11, 22]
    batch = replicate(EngineParams(), seeds=seeds, steps=60)
    for seed, result in zip(seeds, batch):
        solo = run(EngineParams(), seed=seed, steps=60)
        assert result.prices == solo.prices
        assert result.state_fractions == solo.state_fractions


def test_replicate_empty_seed_list():
    assert replicate(EngineParams(), seeds=[], steps=10) == []
