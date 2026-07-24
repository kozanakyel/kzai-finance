"""`main.py engine-map` CLI — routing and output, no network, no LLM.

Mirrors tests/unit_tests/engine/test_engine_realism_command.py. The --signals
path must be provably LLM-free: instantiating the mapper agent in that mode is
a test failure, not just a cost bug.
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
        return _closes(), "fake"

    monkeypatch.setattr(main, "_load_closes_from_provider", _fake)


@pytest.fixture
def no_llm_agent(monkeypatch):
    """Constructing the mapper agent in --signals mode is a failure."""
    import ai.agents.simulation.engine_mapper_agent as agent_module

    class _Forbidden:
        def __init__(self, *args, **kwargs):
            raise AssertionError(
                "EngineParameterMapperAgent constructed in a $0 --signals run"
            )

    monkeypatch.setattr(agent_module, "EngineParameterMapperAgent", _Forbidden)


# ── Argument parsing ─────────────────────────────────────────────────────────

def test_engine_map_is_recognised_as_a_subcommand() -> None:
    """Whitelist regression guard — unknown first tokens rewrite to `analysis`."""
    args = main.parse_args(["engine-map", "--symbol", "ETHUSDT"])
    assert args.command == "engine-map"
    assert args.symbol == "ETHUSDT"


def test_engine_map_defaults() -> None:
    args = main.parse_args(["engine-map"])
    assert args.steps is None
    assert args.replications == 10
    assert args.seed == 42
    assert args.window == main.DEFAULT_ENGINE_REAL_WINDOW_DAYS == 400
    assert args.source == "provider"
    assert args.signals is None
    assert args.json_out is None


# ── $0 --signals path ────────────────────────────────────────────────────────

async def test_signals_path_prints_report_without_llm(
    offline_provider, no_llm_agent, capsys
) -> None:
    await main.handle_engine_map_command(
        main.parse_args(
            [
                "engine-map", "--replications", "2", "--steps", "120",
                "--signals", '{"crowd_excitement": 0.8, "news_shock": 0.6}',
            ]
        )
    )
    out = capsys.readouterr().out
    assert "ENGINE PARAMETER MAP" in out
    assert "--signals override" in out
    assert "crowd_excitement : +0.80" in out
    assert "Gene deltas" in out
    assert "LLM calls this run: 0" in out


async def test_signals_path_moves_only_mapped_genes(
    offline_provider, no_llm_agent, capsys
) -> None:
    # Fearful excitement moves both herding genes AWAY from their bounds
    # (euphoria would clip against them: imitation cap 1.0, threshold floor 0.05).
    await main.handle_engine_map_command(
        main.parse_args(
            [
                "engine-map", "--replications", "2", "--steps", "80",
                "--signals", '{"crowd_excitement": -1.0, "uncertainty": 1.0}',
            ]
        )
    )
    out = capsys.readouterr().out
    # Plan 007 section-2 genes for these two signals:
    for gene in (
        "imitation_strength", "herding_threshold", "pareto_alpha", "trend_beta"
    ):
        assert gene in out
    # Structure-identity genes never move:
    assert "population_shares" not in out
    assert "capital_shares" not in out
    assert "memory_windows" not in out


async def test_neutral_signals_report_no_deltas(
    offline_provider, no_llm_agent, capsys
) -> None:
    await main.handle_engine_map_command(
        main.parse_args(
            ["engine-map", "--replications", "2", "--steps", "80", "--signals", "{}"]
        )
    )
    out = capsys.readouterr().out
    assert "none - neutral signals" in out


async def test_invalid_signals_payload_exits_cleanly(no_llm_agent, capsys) -> None:
    await main.handle_engine_map_command(
        main.parse_args(
            ["engine-map", "--signals", '{"crowd_excitement": 5.0}']
        )
    )
    assert "Invalid --signals payload" in capsys.readouterr().out


async def test_signals_json_out_is_written_and_parsable(
    offline_provider, no_llm_agent, tmp_path
) -> None:
    target = tmp_path / "map.json"
    await main.handle_engine_map_command(
        main.parse_args(
            [
                "engine-map", "--replications", "2", "--steps", "100",
                "--signals", '{"directional_bias": -0.5}',
                "--json-out", str(target),
            ]
        )
    )
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["llm_calls"] == 0
    assert payload["fallback"] is False
    assert payload["signals"]["directional_bias"] == -0.5
    # Bearish bias raises eps_exit off its lower bound; eps_entry is already
    # AT the lower bound (-0.3) so its tilt clips to a no-op.
    assert payload["mapped_params"]["eps_exit"] != payload["default_params"]["eps_exit"]
    assert len(payload["mapped_report"]["model_reports"]) == 2
    assert payload["default_report"]["mean_distance"] >= 0.0


# ── LLM-mapper path (agent mocked) ───────────────────────────────────────────

async def test_mapper_path_uses_agent_and_reports_one_call(
    monkeypatch, capsys
) -> None:
    from ai.engine.parameters import EngineParams
    from ai.schemas.simulation.engine_mapping import (
        EngineParameterSignals,
        MappedEngineParams,
    )
    import ai.agents.simulation.engine_mapper_agent as agent_module

    async def _fake_context(args, provider_order):
        from ai.schemas.simulation.simulation_context import SimulationContext
        from datetime import date

        context = SimulationContext(
            symbol=args.symbol, asset="Bitcoin", simulation_date=date(2026, 7, 24),
            latest_price=100.0, price_change_24h_pct=0.0, price_change_7d_pct=0.0,
            volatility=2.0, overall_sentiment=0.1,
            ml_prediction="NEUTRAL", ml_confidence=0.5,
        )
        return context, _closes(), "fake-db"

    class _StubAgent:
        def __init__(self, *args, **kwargs):
            pass

        async def run(self, context):
            signals = EngineParameterSignals(news_shock=0.4, rationale="stubbed")
            from ai.engine.parameter_mapping import signals_to_params

            return MappedEngineParams(
                params=signals_to_params(signals), signals=signals, fallback=False
            )

    monkeypatch.setattr(main, "_build_engine_map_context", _fake_context)
    monkeypatch.setattr(agent_module, "EngineParameterMapperAgent", _StubAgent)

    await main.handle_engine_map_command(
        main.parse_args(["engine-map", "--replications", "2", "--steps", "80"])
    )
    out = capsys.readouterr().out
    assert "LLM mapper (1 call)" in out
    assert "Rationale: stubbed" in out
    assert "noise_sigma" in out           # news_shock moved it
    assert "LLM calls this run: 1" in out


async def test_mapper_fallback_is_visible(monkeypatch, capsys) -> None:
    from ai.engine.parameters import EngineParams
    from ai.schemas.simulation.engine_mapping import (
        EngineParameterSignals,
        MappedEngineParams,
    )
    import ai.agents.simulation.engine_mapper_agent as agent_module

    async def _fake_context(args, provider_order):
        return object(), _closes(), "fake"

    class _FallbackAgent:
        def __init__(self, *args, **kwargs):
            pass

        async def run(self, context):
            return MappedEngineParams(
                params=EngineParams(),
                signals=EngineParameterSignals(rationale="mapper failed: boom"),
                fallback=True,
            )

    monkeypatch.setattr(main, "_build_engine_map_context", _fake_context)
    monkeypatch.setattr(agent_module, "EngineParameterMapperAgent", _FallbackAgent)

    await main.handle_engine_map_command(
        main.parse_args(["engine-map", "--replications", "2", "--steps", "80"])
    )
    out = capsys.readouterr().out
    assert "Fallback         : YES" in out
    assert "none - neutral signals" in out


# ── Degenerate input ─────────────────────────────────────────────────────────

async def test_empty_history_exits_cleanly(monkeypatch, no_llm_agent, capsys) -> None:
    async def _empty(symbol, days, provider_order):
        return [], "fake"

    monkeypatch.setattr(main, "_load_closes_from_provider", _empty)
    await main.handle_engine_map_command(
        main.parse_args(["engine-map", "--signals", "{}"])
    )
    assert "No usable price history" in capsys.readouterr().out
