"""Calibration artifact readers for the GA dashboard (plan 009 D8/D10).

This module's whole contract: **file reads only** — no DB, no LLM, no network.
It globs ``outputs/calibration/`` for run directories the ``engine-calibrate``
CLI wrote: ``generations.jsonl`` (streamed, one line per generation — present
while a run is still in flight) and ``result.json`` (the atomic final verdict —
its absence means "in progress or aborted"). The short cache TTL lets the page
watch a live run converge without rereading files on every rerun.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
CALIBRATION_DIR = REPO_ROOT / "outputs" / "calibration"

_WATCH_TTL_SECONDS = 30


@st.cache_data(ttl=_WATCH_TTL_SECONDS, show_spinner=False)
def list_calibration_runs() -> list[dict]:
    """Run directories, newest first. ``complete`` = result.json exists."""
    if not CALIBRATION_DIR.exists():
        return []
    runs: list[dict] = []
    for run_dir in sorted(CALIBRATION_DIR.iterdir(), reverse=True):
        jsonl = run_dir / "generations.jsonl"
        if not run_dir.is_dir() or not jsonl.exists():
            continue
        n_generations = sum(
            1 for line in jsonl.read_text(encoding="utf-8").splitlines() if line.strip()
        )
        runs.append(
            {
                "name": run_dir.name,
                "path": str(run_dir),
                "complete": (run_dir / "result.json").exists(),
                "generations_logged": n_generations,
            }
        )
    return runs


@st.cache_data(ttl=_WATCH_TTL_SECONDS, show_spinner=False)
def load_generations(run_path: str) -> list[dict]:
    """The streamed per-generation records, oldest first."""
    jsonl = Path(run_path) / "generations.jsonl"
    if not jsonl.exists():
        return []
    return [
        json.loads(line)
        for line in jsonl.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


@st.cache_data(ttl=_WATCH_TTL_SECONDS, show_spinner=False)
def load_result(run_path: str) -> dict | None:
    """The final verdict payload, or None while the run is still in flight."""
    result = Path(run_path) / "result.json"
    if not result.exists():
        return None
    return json.loads(result.read_text(encoding="utf-8"))
