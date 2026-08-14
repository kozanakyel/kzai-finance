"""Daily numeric-engine forecast — the $0 second track record (plan 010).

Runs the pure-numpy population engine with the best available θ (the latest MET
GA calibration when one exists, the tuned default otherwise), optionally tilted
by the daily LLM mapper signals, and folds the replication distribution into an
honest directional verdict via ``ai.engine.forecast.derive_forecast``.

**One engine step ≈ one daily bar** — the same convention the realism score uses
(engine log-returns are compared against daily-close stylized facts). The short
horizon (1 step) reads as tomorrow, the medium horizon (7 steps) as one week.
A modeling convention, not a fact; pinned here and in ``ai/engine/forecast.py``.

Rows land in the existing append-only ``simulation_runs`` log under their own
``engine_version`` (``ENGINE_FORECAST_VERSION``), so the track-record evaluator's
engine segmentation separates them from the LLM chain's verdicts for free. The
θ provenance, signals and seeds ride in the payload — every forecast is
reproducible from its own row.

Expected honesty note: on ``--no-llm`` days the signals are neutral and a
symmetric θ makes near-NEUTRAL verdicts the norm. That is the correct output of
an uninformed model, not a bug — the daily directional information enters
through the mapper's ``directional_bias`` tilt.
"""
from __future__ import annotations

from datetime import date, datetime

from ai.agents.simulation.engine_mapper_agent import EngineParameterMapperAgent
from ai.engine import EngineParams, derive_forecast, replicate
from ai.ml.feature_engineering import FeatureEngineer
from ai.schemas.simulation.engine_forecast import EngineForecastResult
from ai.schemas.simulation.simulation_context import SimulationContext
from core.domain.repositories import IDataStore
from core.domain.simulation_record import SimulationRunRecord
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.engine_forecast")

# Bumped whenever the forecast derivation, horizons, seed convention — or the θ
# basis — change: rows from different versions are not comparable and the
# evaluator segments on it. v2: `fetch_latest_met` now excludes `fake:*`-source
# calibrations, so the base θ reverted from a synthetic-data artifact (all of
# v1's rows, 2026-07-25 → 07-31) to the realism-tuned default.
#
# v3: the echoed `ml_prediction` is now the day's real XGBoost call (or NULL),
# not the "NEUTRAL"/0.5 default that `build_simulation_context` invents when a
# snapshot carries no prediction. Every v1 and v2 row (2026-07-25 → 2026-08-13)
# stored a fabricated NEUTRAL, so `evaluate --engine engine-numeric-v1|v2`
# reports an "XGBoost baseline" that is really an always-NEUTRAL forecaster. The
# engine's own verdict columns are unaffected and stay comparable; the version
# bump exists so the *baseline* column is not silently mixed across the fix.
ENGINE_FORECAST_VERSION = "engine-numeric-v3"

SHORT_HORIZON_STEPS = 1
MEDIUM_HORIZON_STEPS = 7
DEFAULT_STEPS = 30
DEFAULT_REPLICATIONS = 64

_DIRECTION_TO_BIAS = {"UP": "bullish", "DOWN": "bearish", "NEUTRAL": "neutral"}


def seed_base_for(forecast_date: date) -> int:
    """Deterministic per-day seed base — same date ⇒ same seeds ⇒ same verdict."""
    return int(f"{forecast_date:%Y%m%d}")


async def run_engine_forecast(
    *,
    symbol: str,
    forecast_date: date,
    closes: list[float],
    base_theta: EngineParams,
    theta_source: str,
    calibration_run_id: str | None = None,
    context: SimulationContext | None = None,
    use_mapper: bool = False,
    seed_base: int | None = None,
    replications: int = DEFAULT_REPLICATIONS,
    steps: int = DEFAULT_STEPS,
    source: str = "",
    ml_prediction: str | None = None,
    ml_confidence: float | None = None,
    ml_source: str | None = None,
) -> EngineForecastResult:
    """One daily forecast: (optional mapper tilt) → replicate → two horizon verdicts.

    ``use_mapper=True`` requires a ``context`` and spends exactly one LLM call
    (~$0.005); the mapper never raises — a bad LLM day degrades to ``base_theta``
    with ``mapper_fallback=True`` recorded. Everything else is $0 numpy.

    ``ml_prediction``/``ml_confidence`` are the day's real XGBoost call, supplied
    by the caller (the engine runs no ML model of its own). They are **not** read
    off ``context``: ``build_simulation_context`` substitutes "NEUTRAL"/0.5 when a
    snapshot carries no prediction, and echoing that default onto the row turned
    the track record's XGBoost baseline into an always-NEUTRAL forecaster. Left
    unset, they stay NULL — unmeasured stays NULL.
    """
    if not closes:
        raise ValueError("run_engine_forecast needs at least one real close")

    signals = None
    mapper_fallback: bool | None = None
    llm_calls = 0
    theta = base_theta

    if use_mapper:
        if context is None:
            raise ValueError("use_mapper=True requires a SimulationContext")
        mapped = await EngineParameterMapperAgent().run(context, base=base_theta)
        theta = mapped.params
        signals = mapped.signals
        mapper_fallback = mapped.fallback
        llm_calls = 0 if mapped.fallback else 1

    base = seed_base_for(forecast_date) if seed_base is None else seed_base
    seeds = [base + k for k in range(replications)]
    results = replicate(theta, seeds=seeds, steps=steps)

    threshold = FeatureEngineer.DIRECTION_THRESHOLD
    short = derive_forecast(
        results, horizon_steps=SHORT_HORIZON_STEPS, threshold_pct=threshold
    )
    medium = derive_forecast(
        results, horizon_steps=MEDIUM_HORIZON_STEPS, threshold_pct=threshold
    )

    return EngineForecastResult(
        symbol=symbol,
        forecast_date=forecast_date,
        generated_at=datetime.now(),
        engine_version=ENGINE_FORECAST_VERSION,
        short=short,
        medium=medium,
        theta=theta.model_dump(),
        theta_source=theta_source,
        calibration_run_id=calibration_run_id,
        signals=signals,
        mapper_fallback=mapper_fallback,
        llm_calls=llm_calls,
        latest_price=float(closes[-1]),
        closes_used=len(closes),
        source=source,
        steps=steps,
        replications=replications,
        seed_base=base,
        ml_prediction=ml_prediction,
        ml_confidence=ml_confidence,
        ml_source=ml_source,
    )


def forecast_to_record(result: EngineForecastResult) -> SimulationRunRecord:
    """Flatten a forecast into a `simulation_runs` row. Pure, no I/O.

    Field semantics differ from the LLM chain's rows — the shared columns carry
    the nearest engine-native quantity, and the payload says exactly which:

    * biases/confidence — replication agreement (short horizon for short bias
      and confidence, medium horizon for medium bias);
    * pressures — capital-weighted state mix at the short horizon;
    * ``weighted_capital_flow`` — mean excess demand over the short horizon;
    * ``dominant_emotion`` — the dominant capital-weighted state name (the
      engine has states, not emotions — no LLM pretended otherwise);
    * ``capital_weighted_herding`` — None: the engine does not measure the
      headcount-vs-capital split, and unmeasured stays NULL.
    * ``ml_prediction``/``ml_confidence`` — the day's real XGBoost call passed in
      by the caller, or None. The engine runs no ML model, so there is nothing to
      invent here; the evaluator's XGBoost baseline skips NULL rows.
    """
    short = result.short
    if short.mean_excess_demand > 0:
        net_bias = "bullish"
    elif short.mean_excess_demand < 0:
        net_bias = "bearish"
    else:
        net_bias = "neutral"

    return SimulationRunRecord(
        symbol=result.symbol,
        simulation_date=result.forecast_date,
        generated_at=result.generated_at,
        engine_version=result.engine_version,
        final_short_term_bias=_DIRECTION_TO_BIAS[short.direction],
        final_medium_term_bias=_DIRECTION_TO_BIAS[result.medium.direction],
        final_confidence=short.confidence,
        total_buy_pressure=short.buy_fraction,
        total_sell_pressure=short.sell_fraction,
        total_hold_percentage=short.hold_fraction,
        weighted_capital_flow=short.mean_excess_demand,
        dominant_emotion=short.dominant_state,
        net_market_bias=net_bias,
        herding_intensity=short.mean_herding_intensity,
        herding_direction=short.mean_herding_direction,
        capital_weighted_herding=None,
        ml_prediction=result.ml_prediction,
        ml_confidence=result.ml_confidence,
        latest_price=result.latest_price,
        payload=result.model_dump(mode="json"),
    )


async def persist_engine_forecast(
    result: EngineForecastResult,
    store: IDataStore,
) -> SimulationRunRecord | None:
    """Write the forecast row; on failure warn and return None, never raise."""
    record = forecast_to_record(result)
    try:
        await store.upsert_simulations([record])
    except Exception as exc:
        logger.warning(
            "engine_forecast_persist_failed symbol=%s date=%s: %r — result not stored",
            result.symbol,
            result.forecast_date,
            exc,
        )
        return None
    logger.info(
        "engine_forecast_persisted symbol=%s date=%s run_id=%s theta=%s",
        result.symbol,
        result.forecast_date,
        record.run_id,
        result.theta_source,
    )
    return record
