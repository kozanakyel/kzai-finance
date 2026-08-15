"""Numeric population engine — pure numpy, zero LLM (plan 006, M2).

Scope after the 2026-08-15 removal: this package simulates a population and
reports how closely its output statistics match a real return series. It no
longer produces forecasts and is no longer calibrated by a search algorithm —
see ``docs/notes/2026-08-14-reality-audit.md`` for why both were removed.

Public surface re-exported here; see ``ai/engine/AGENTS.md`` for the invariants
every module in this package must keep.
"""
from __future__ import annotations

from ai.engine.parameters import (
    ARCHETYPE_ORDER,
    STATE_ORDER,
    AgentState,
    EngineParams,
    EngineStructure,
    GeneSpec,
    GENE_SPECS,
    from_vector,
    to_vector,
)
from ai.engine.population_engine import (
    EngineRunResult,
    RealismReport,
    realism,
    replicate,
    run,
)

__all__ = [
    "ARCHETYPE_ORDER",
    "STATE_ORDER",
    "AgentState",
    "EngineParams",
    "EngineStructure",
    "GeneSpec",
    "GENE_SPECS",
    "from_vector",
    "to_vector",
    "EngineRunResult",
    "RealismReport",
    "realism",
    "replicate",
    "run",
]
