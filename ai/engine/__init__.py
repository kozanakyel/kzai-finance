"""Numeric population engine — pure numpy, zero LLM (plan 006, M2).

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
from ai.engine.forecast import EngineForecast, derive_forecast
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
    "EngineForecast",
    "derive_forecast",
    "realism",
    "replicate",
    "run",
]
