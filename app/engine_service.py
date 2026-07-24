"""Engine access for the playground page — $0 runs plus the one paid action.

``app/services.py`` promises to be the app's only DB touchpoint with zero LLM
calls, and this module exists so that promise stays checkable in one file. Its
own contract (plan 008 D2): the cached functions run the pure-numpy engine —
deterministic, seeded, no network — and ``run_llm_mapper_today`` is the single
place the playground can spend money, only ever behind the page's confirm gate.

Caching the engine is sound because a run is a pure function of
``(params, seed, steps)`` — a cache hit *is* the run. Keys carry the params as
their JSON dump so distinct θ never collide; entries are a few MB each and the
300s TTL bounds the footprint.
"""
from __future__ import annotations

import argparse
from typing import Any

import streamlit as st

from ai.engine import EngineParams, EngineRunResult, RealismReport, realism, replicate
from ai.schemas.simulation.engine_mapping import MappedEngineParams
from app.services import CACHE_TTL_SECONDS, _run_with_fresh_store


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Simulating the crowd…")
def run_engine_cached(
    params_json: str, seeds: tuple[int, ...], steps: int
) -> list[EngineRunResult]:
    """One seeded replication set for a θ. Pure numpy, zero LLM, zero network."""
    params = EngineParams.model_validate_json(params_json)
    return replicate(params, seeds=list(seeds), steps=steps)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Scoring realism…")
def realism_cached(
    params_json: str, seeds: tuple[int, ...], steps: int, closes: tuple[float, ...]
) -> RealismReport:
    """Stylized-facts distance between a θ's replications and the real closes."""
    results = run_engine_cached(params_json, seeds, steps)
    return realism(results, list(closes))


def run_llm_mapper_today(symbol: str, window: int = 400) -> MappedEngineParams:
    """Today's context → four signals → tilted θ. Exactly one LLM call (~$0.005).

    Never cached — money moves only on an explicit, confirmed click. Reuses the
    `engine-map` CLI's context assembly with an injected store so the DB work
    runs on this interaction's own NullPool engine (plan 008 D3 — see the
    event-loop rationale in ``app/services.py``). The agent never raises: a bad
    call comes back as ``fallback=True`` with neutral signals.
    """
    from ai.agents.simulation.engine_mapper_agent import EngineParameterMapperAgent
    from main import _build_engine_map_context

    async def work(store: Any) -> MappedEngineParams:
        args = argparse.Namespace(symbol=symbol, window=window, source="db")
        context, _closes, _source = await _build_engine_map_context(
            args, None, store=store
        )
        return await EngineParameterMapperAgent().run(context)

    return _run_with_fresh_store(work)
