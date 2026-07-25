"""EngineParameterMapperAgent — service-level mocks per the house rule (plan 007)."""
from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

from ai.agents.simulation.engine_mapper_agent import EngineParameterMapperAgent
from ai.engine.parameter_mapping import signals_to_params
from ai.engine.parameters import EngineParams
from ai.schemas.simulation.engine_mapping import (
    EngineParameterSignals,
    MappedEngineParams,
)
from ai.schemas.simulation.simulation_context import SimulationContext


def _make_context() -> SimulationContext:
    return SimulationContext(
        symbol="BTCUSDT",
        asset="Bitcoin",
        simulation_date=date(2026, 7, 24),
        latest_price=95000.0,
        price_change_24h_pct=2.5,
        price_change_7d_pct=5.0,
        volatility=3.2,
        overall_sentiment=0.35,
        news_headlines=["BTC ETF inflows surge"],
        ml_prediction="UP",
        ml_confidence=0.72,
    )


def _make_agent() -> EngineParameterMapperAgent:
    # The config is never used once execute() is mocked at the service level.
    agent = EngineParameterMapperAgent.__new__(EngineParameterMapperAgent)
    agent._config = None
    agent._service = AsyncMock()
    return agent


async def test_happy_path_tilts_theta_from_signals() -> None:
    signals = EngineParameterSignals(
        crowd_excitement=0.5, news_shock=0.4, rationale="hype day"
    )
    agent = _make_agent()
    agent._service.execute = AsyncMock(return_value=signals)

    mapped = await agent.run(_make_context())

    assert isinstance(mapped, MappedEngineParams)
    assert mapped.fallback is False
    assert mapped.signals == signals
    assert mapped.params == signals_to_params(signals)
    assert mapped.params != EngineParams()  # non-neutral signals moved genes


async def test_neutral_signals_return_default_theta() -> None:
    agent = _make_agent()
    agent._service.execute = AsyncMock(return_value=EngineParameterSignals())

    mapped = await agent.run(_make_context())

    assert mapped.fallback is False
    assert mapped.params == EngineParams()


async def test_service_failure_falls_back_to_default_theta() -> None:
    """A bad day for the LLM is just a default-theta day."""
    agent = _make_agent()
    agent._service.execute = AsyncMock(side_effect=RuntimeError("API down"))

    mapped = await agent.run(_make_context())

    assert mapped.fallback is True
    assert mapped.params == EngineParams()
    assert mapped.signals.crowd_excitement == 0.0
    assert "mapper failed" in mapped.signals.rationale


async def test_base_theta_is_tilted_not_replaced() -> None:
    """Plan 010: a calibrated base theta must survive under the daily tilt."""
    base = EngineParams(a_up=0.15, noise_sigma=0.007, herding_threshold=0.22)
    signals = EngineParameterSignals(crowd_excitement=0.5, news_shock=0.4)
    agent = _make_agent()
    agent._service.execute = AsyncMock(return_value=signals)

    mapped = await agent.run(_make_context(), base=base)

    assert mapped.fallback is False
    assert mapped.params == signals_to_params(signals, base=base)
    # Genes the tilt never touches keep the calibrated values.
    assert mapped.params.a_up == base.a_up


async def test_fallback_returns_the_given_base_theta() -> None:
    """A bad LLM day must not discard calibration — it degrades to the base."""
    base = EngineParams(a_up=0.15, noise_sigma=0.007)
    agent = _make_agent()
    agent._service.execute = AsyncMock(side_effect=RuntimeError("API down"))

    mapped = await agent.run(_make_context(), base=base)

    assert mapped.fallback is True
    assert mapped.params == base


async def test_validation_failure_also_falls_back() -> None:
    """Out-of-range signals surface as ExternalAPIError from the service —
    same fallback path as a network failure."""
    from core.exceptions.errors import ExternalAPIError

    agent = _make_agent()
    agent._service.execute = AsyncMock(
        side_effect=ExternalAPIError("signal 3.0 outside bounds")
    )
    mapped = await agent.run(_make_context())
    assert mapped.fallback is True
    assert mapped.params == EngineParams()
