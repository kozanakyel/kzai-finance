"""`main.py engine-calibrate` CLI — routing, artifacts, output (plan 009).

Mirrors tests/unit_tests/engine/test_engine_realism_command.py: no network,
tiny GA configs, monkeypatched closes. Mechanics only — the M3 verdict is
asserted to be *printed*, never to be MET.
"""
from __future__ import annotations

import json
import math

import pytest

import main
from ai.engine.calibration import GenerationRecord
from ai.engine.parameters import EngineParams


def _closes(n: int = 400) -> list[float]:
    prices = [100.0]
    for i in range(n):
        prices.append(
            prices[-1] * (1.0 + 0.012 * math.sin(i * 1.7) + 0.005 * math.sin(i * 0.37))
        )
    return prices


TINY_ARGS = [
    "engine-calibrate",
    "--generations", "2",
    "--population", "6",
    "--replications", "1",
    "--steps", "60",
    "--window", "320",
    "--holdout", "100",
]


@pytest.fixture
def offline_provider(monkeypatch):
    async def _fake(symbol, days, provider_order):
        return _closes(days), f"fake:{','.join(provider_order or ['default'])}"

    monkeypatch.setattr(main, "_load_closes_from_provider", _fake)


class _FakeStore:
    """Keeps the calibrate handler's plan-010 DB persist off the real database."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.written: list = []

    async def initialize(self) -> None:
        return None

    async def upsert_calibrations(self, records) -> None:
        if self.fail:
            raise RuntimeError("connection refused")
        self.written.extend(records)


# ── Argument parsing ─────────────────────────────────────────────────────────

def test_engine_calibrate_is_recognised_as_a_subcommand() -> None:
    """Whitelist regression guard — unknown first tokens rewrite to `analysis`."""
    args = main.parse_args(["engine-calibrate", "--symbol", "ETHUSDT"])
    assert args.command == "engine-calibrate"
    assert args.symbol == "ETHUSDT"


def test_engine_calibrate_defaults() -> None:
    args = main.parse_args(["engine-calibrate"])
    assert args.window == main.DEFAULT_CALIBRATION_WINDOW_DAYS == 550
    assert args.holdout == main.DEFAULT_CALIBRATION_HOLDOUT_DAYS == 150
    assert args.generations == 60
    assert args.population == 50
    assert args.replications == 10
    assert args.steps is None
    assert args.seed == 42
    assert args.engine_seed == 10_000
    assert args.source == "provider"
    assert args.out_dir == "outputs/calibration"


def test_engine_realism_gains_params_file() -> None:
    args = main.parse_args(["engine-realism", "--params-file", "theta.json"])
    assert args.params_file == "theta.json"


# ── Handler behaviour ────────────────────────────────────────────────────────

async def test_run_writes_artifacts_and_prints_verdict(
    offline_provider, tmp_path, capsys
) -> None:
    store = _FakeStore()
    await main.handle_engine_calibrate_command(
        main.parse_args([*TINY_ARGS, "--out-dir", str(tmp_path)]), store=store
    )
    out = capsys.readouterr().out
    assert "ENGINE CALIBRATION" in out
    assert "Exit criterion (M3)" in out
    assert ("MET" in out) or ("NOT MET" in out)
    assert "Zero LLM calls" in out

    # Plan 010: the finished run is also persisted to calibration_runs.
    assert "DB row           : calibration_runs" in out
    assert len(store.written) == 1
    assert store.written[0].run_dir == list(tmp_path.iterdir())[0].name

    run_dirs = list(tmp_path.iterdir())
    assert len(run_dirs) == 1
    run_dir = run_dirs[0]

    # generations.jsonl: one parseable GenerationRecord per generation.
    lines = (run_dir / "generations.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    records = [GenerationRecord.model_validate_json(line) for line in lines]
    assert [r.generation for r in records] == [0, 1]

    # result.json: the final verdict payload.
    payload = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
    assert payload["verdict"] in ("MET", "NOT MET")
    assert payload["verdict"] == (
        "MET" if payload["walk_forward"]["beats_default_out_of_sample"] else "NOT MET"
    )
    assert payload["best_fitness"] <= payload["default_fitness"]
    assert len(payload["gene_deltas"]) == 29
    assert payload["config"]["population_size"] == 6

    # theta.json round-trips into EngineParams and matches best_params.
    theta = EngineParams.model_validate_json(
        (run_dir / "theta.json").read_text(encoding="utf-8")
    )
    assert theta.model_dump() == payload["best_params"]


async def test_db_persist_failure_never_sinks_the_run(
    offline_provider, tmp_path, capsys
) -> None:
    """Plan 010: file artifacts stay primary — a dead DB is a caption, not a crash."""
    await main.handle_engine_calibrate_command(
        main.parse_args([*TINY_ARGS, "--out-dir", str(tmp_path)]),
        store=_FakeStore(fail=True),
    )
    out = capsys.readouterr().out
    assert "persist failed" in out
    run_dirs = list(tmp_path.iterdir())
    assert len(run_dirs) == 1
    assert (run_dirs[0] / "result.json").exists()


async def test_short_history_exits_cleanly(monkeypatch, tmp_path, capsys) -> None:
    async def _short(symbol, days, provider_order):
        return _closes(120), "fake"

    monkeypatch.setattr(main, "_load_closes_from_provider", _short)
    await main.handle_engine_calibrate_command(
        main.parse_args([*TINY_ARGS, "--out-dir", str(tmp_path)])
    )
    out = capsys.readouterr().out
    assert "Cannot calibrate" in out
    assert list(tmp_path.iterdir()) == []      # no half-written run directory


async def test_invalid_ga_config_exits_cleanly(
    offline_provider, tmp_path, capsys
) -> None:
    await main.handle_engine_calibrate_command(
        main.parse_args(
            [
                "engine-calibrate", "--population", "2", "--generations", "1",
                "--replications", "1", "--window", "320", "--holdout", "100",
                "--out-dir", str(tmp_path),
            ]
        )
    )
    assert "Invalid GA configuration" in capsys.readouterr().out


# ── engine-realism --params-file (D9) ────────────────────────────────────────

async def test_params_file_round_trip(offline_provider, tmp_path, capsys) -> None:
    theta = EngineParams(noise_sigma=0.02)
    theta_path = tmp_path / "theta.json"
    theta_path.write_text(theta.model_dump_json(indent=2), encoding="utf-8")

    await main.handle_engine_realism_command(
        main.parse_args(
            [
                "engine-realism", "--replications", "2", "--steps", "60",
                "--params-file", str(theta_path),
            ]
        )
    )
    out = capsys.readouterr().out
    assert f"Theta source     : {theta_path}" in out
    assert "ENGINE REALISM" in out


async def test_params_file_missing_exits_cleanly(
    offline_provider, tmp_path, capsys
) -> None:
    await main.handle_engine_realism_command(
        main.parse_args(
            [
                "engine-realism", "--params-file", str(tmp_path / "nope.json"),
            ]
        )
    )
    assert "Could not load --params-file" in capsys.readouterr().out


async def test_params_file_invalid_json_exits_cleanly(
    offline_provider, tmp_path, capsys
) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{\"noise_sigma\": 99.0}", encoding="utf-8")
    await main.handle_engine_realism_command(
        main.parse_args(["engine-realism", "--params-file", str(bad)])
    )
    assert "Could not load --params-file" in capsys.readouterr().out
