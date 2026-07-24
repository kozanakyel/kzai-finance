"""`main.py engine-realism` CLI — routing and output, no network access.

Mirrors tests/unit_tests/analytics/test_metrics_command.py.
"""
from __future__ import annotations

import json
import math

import pytest

import main


def _closes(n: int = 400) -> list[float]:
    prices = [100.0]
    for i in range(n):
        prices.append(
            prices[-1] * (1.0 + 0.012 * math.sin(i * 1.7) + 0.005 * math.sin(i * 0.37))
        )
    return prices


@pytest.fixture
def offline_provider(monkeypatch):
    async def _fake(symbol, days, provider_order):
        return _closes(), f"fake:{','.join(provider_order or ['default'])}"

    monkeypatch.setattr(main, "_load_closes_from_provider", _fake)


# ── Argument parsing ─────────────────────────────────────────────────────────

def test_engine_realism_is_recognised_as_a_subcommand() -> None:
    """Whitelist regression guard — unknown first tokens rewrite to `analysis`."""
    args = main.parse_args(["engine-realism", "--symbol", "ETHUSDT"])
    assert args.command == "engine-realism"
    assert args.symbol == "ETHUSDT"


def test_engine_realism_defaults() -> None:
    args = main.parse_args(["engine-realism"])
    assert args.steps is None
    assert args.replications == 10
    assert args.seed == 42
    assert args.window == main.DEFAULT_ENGINE_REAL_WINDOW_DAYS == 400
    assert args.source == "provider"
    assert args.json_out is None


def test_source_choices_are_restricted() -> None:
    with pytest.raises(SystemExit):
        main.parse_args(["engine-realism", "--source", "carrier-pigeon"])


# ── Handler behaviour ────────────────────────────────────────────────────────

async def test_prints_report_and_exit_criterion(offline_provider, capsys) -> None:
    await main.handle_engine_realism_command(
        main.parse_args(
            ["engine-realism", "--replications", "2", "--steps", "120"]
        )
    )
    out = capsys.readouterr().out
    assert "ENGINE REALISM" in out
    assert "excess_kurtosis" in out
    assert "Exit criterion" in out
    assert ("MET" in out) or ("NOT MET" in out)   # verdict printed either way
    assert "Zero LLM calls" in out


async def test_replication_seeds_reported(offline_provider, capsys) -> None:
    await main.handle_engine_realism_command(
        main.parse_args(
            ["engine-realism", "--replications", "3", "--seed", "7", "--steps", "80"]
        )
    )
    out = capsys.readouterr().out
    assert "seeds 7..9" in out
    assert "Replications     : 3" in out


async def test_empty_history_exits_cleanly(monkeypatch, capsys) -> None:
    async def _empty(symbol, days, provider_order):
        return [], "fake"

    monkeypatch.setattr(main, "_load_closes_from_provider", _empty)
    await main.handle_engine_realism_command(main.parse_args(["engine-realism"]))
    assert "No usable price history" in capsys.readouterr().out


async def test_json_out_is_written_and_parsable(offline_provider, tmp_path) -> None:
    target = tmp_path / "engine.json"
    await main.handle_engine_realism_command(
        main.parse_args(
            [
                "engine-realism", "--replications", "2", "--steps", "100",
                "--json-out", str(target),
            ]
        )
    )
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert set(payload) == {
        "symbol", "source", "closes_loaded", "replications", "steps",
        "seeds", "params", "report",
    }
    assert payload["replications"] == 2
    assert payload["steps"] == 100
    assert len(payload["report"]["model_reports"]) == 2
    assert payload["report"]["mean_distance"] >= 0.0


async def test_deterministic_across_invocations(offline_provider, capsys) -> None:
    """Same seed, same steps → byte-identical report body."""
    argv = ["engine-realism", "--replications", "2", "--steps", "60"]
    await main.handle_engine_realism_command(main.parse_args(argv))
    first = capsys.readouterr().out
    await main.handle_engine_realism_command(main.parse_args(argv))
    second = capsys.readouterr().out
    # Engine speed (ms) varies run to run; strip that line before comparing.
    strip = lambda s: "\n".join(
        line for line in s.splitlines() if "Engine speed" not in line
    )
    assert strip(first) == strip(second)
