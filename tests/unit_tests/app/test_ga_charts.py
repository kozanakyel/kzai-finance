"""GA calibration chart builders (plan 009) — smoke-level, like the plan 008
engine chart tests: `charts.py` imports no Streamlit and nothing from the repo,
so it is unit-testable with plain data.
"""
from __future__ import annotations

import plotly.graph_objects as go

from app.components.charts import (
    GA_CALIBRATED,
    GA_DEFAULT,
    distance_contributions,
    fitness_comparison,
    ga_convergence,
)


def test_ga_colors_are_distinct_existing_palette():
    assert GA_CALIBRATED != GA_DEFAULT


def test_convergence_two_traces_best_leads():
    fig = ga_convergence([0, 1, 2], [3.0, 2.0, 1.5], [5.0, 4.0, 3.5])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 2
    assert list(fig.data[1].y) == [3.0, 2.0, 1.5]        # best drawn on top
    assert fig.data[1].line.color == GA_CALIBRATED


def test_convergence_empty_input_is_safe():
    fig = ga_convergence([], [], [])
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 0
    assert fig.layout.annotations                          # n/a message shown


def test_comparison_two_series_over_two_windows():
    fig = fitness_comparison(1.0, 2.0, 1.5, 2.5)
    assert len(fig.data) == 2
    assert list(fig.data[0].y) == [1.0, 1.5]               # calibrated
    assert list(fig.data[1].y) == [2.0, 2.5]               # default
    assert fig.data[0].marker.color == GA_CALIBRATED
    assert fig.data[1].marker.color == GA_DEFAULT


def test_comparison_missing_report_is_safe():
    fig = fitness_comparison(None, None, None, None)
    assert len(fig.data) == 0
    assert fig.layout.annotations


def test_contributions_sorted_desc_with_reference():
    calibrated = {"std_return": 0.1, "excess_kurtosis": 0.9, "acf_abs_1": 0.4}
    default = {"std_return": 0.2, "excess_kurtosis": 1.5, "acf_abs_1": 0.3}
    fig = distance_contributions(calibrated, default)
    assert len(fig.data) == 2
    assert list(fig.data[0].y) == ["excess_kurtosis", "acf_abs_1", "std_return"]
    assert list(fig.data[0].x) == [0.9, 0.4, 0.1]
    assert list(fig.data[1].x) == [1.5, 0.3, 0.2]          # same metric order


def test_contributions_without_reference_single_trace():
    fig = distance_contributions({"std_return": 0.1})
    assert len(fig.data) == 1


def test_contributions_empty_is_safe():
    fig = distance_contributions({})
    assert len(fig.data) == 0
    assert fig.layout.annotations
