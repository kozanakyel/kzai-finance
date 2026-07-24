"""Smoke tests for the plan 008 engine chart builders.

First (and deliberately only) app-layer tests: ``app/components/charts.py``
imports plotly and math but no Streamlit and nothing from the repo, so it is
the one app module testable without a Streamlit runtime. The builders are
smoke-tested (figure type, trace counts, empty-input safety), and the 6-state
palette is pinned against the engine's ``STATE_ORDER`` — the coupling charts.py
itself is not allowed to import.
"""
from __future__ import annotations

import plotly.graph_objects as go

from ai.engine import STATE_ORDER
from app.components.charts import (
    STATE_COLORS,
    engine_price_paths,
    herding_strip,
    state_fractions_area,
)

N_STATES = len(STATE_ORDER)


def _fake_paths(n_seeds: int = 3, steps: int = 20) -> list[list[float]]:
    return [
        [100.0 + seed + 0.5 * step for step in range(steps + 1)]
        for seed in range(n_seeds)
    ]


def _fake_fractions(steps: int = 20) -> list[list[float]]:
    return [[1.0 / N_STATES] * N_STATES for _ in range(steps)]


# ── STATE_COLORS is pinned to the engine's state space ───────────────────────

def test_state_colors_match_engine_state_order():
    assert list(STATE_COLORS) == [state.value for state in STATE_ORDER]


def test_state_colors_are_distinct():
    assert len(set(STATE_COLORS.values())) == N_STATES


# ── engine_price_paths ───────────────────────────────────────────────────────

def test_price_paths_one_trace_per_seed():
    fig = engine_price_paths(_fake_paths(3), seeds=[42, 43, 44])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 3


def test_price_paths_single_seed():
    fig = engine_price_paths(_fake_paths(1), seeds=[7])
    assert len(fig.data) == 1


def test_price_paths_empty_input_is_safe():
    fig = engine_price_paths([], seeds=[])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 0


# ── state_fractions_area ─────────────────────────────────────────────────────

def test_state_area_one_trace_per_state():
    names = [state.value for state in STATE_ORDER]
    fig = state_fractions_area(_fake_fractions(), names)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == N_STATES
    assert [trace.name for trace in fig.data] == [n.replace("_", " ") for n in names]


def test_state_area_empty_input_is_safe():
    fig = state_fractions_area([], [state.value for state in STATE_ORDER])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 0


# ── herding_strip ────────────────────────────────────────────────────────────

def test_herding_strip_signs_color_the_bars():
    fig = herding_strip(direction=[1.0, -1.0, 0.0], intensity=[0.5, 0.5, 0.5])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 1
    assert list(fig.data[0].y) == [0.5, -0.5, 0.0]


def test_herding_strip_empty_input_is_safe():
    fig = herding_strip([], [])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 0
