"""Financial market simulation chain.

Orchestrates all simulation agents in sequence:
  1. ScenarioGeneratorAgent    → OracleScenarioSet
  2. PopulationSimulationAgent → MarketPressureResult  (6 personality agents in parallel)
  3. MarketMakerAgent          → MarketMakerDecision
  4. GameTheoristAgent         → GameTheoryEvaluation
  5. SimulationReportAgent     → SimulationResult

MarketMaker (step 3) runs BEFORE GameTheorist (step 4): the game theorist
consumes the market maker's decision as input, so the two cannot be parallelized.
"""
from __future__ import annotations

import asyncio

from ai.agents.simulation.game_theorist_agent import GameTheoristAgent
from ai.agents.simulation.market_maker_agent import MarketMakerAgent
from ai.agents.simulation.population_simulation_agent import PopulationSimulationAgent
from ai.agents.simulation.scenario_generator_agent import ScenarioGeneratorAgent
from ai.agents.simulation.simulation_report_agent import SimulationReportAgent
from ai.schemas.simulation.personality import FinancialPersonalityProfile
from ai.schemas.simulation.simulation_context import ContextMarketStats, SimulationContext
from ai.schemas.simulation.simulation_result import SimulationResult
from core.analytics import excess_kurtosis, latest_rsi, log_returns, std_return
from core.domain.reporting import MarketSnapshot
from core.domain.repositories import IDataStore
from core.domain.simulation_record import SimulationRunRecord
from infra.libs.logger import get_logger
from utils.symbols import symbol_to_asset

logger = get_logger("ai.chains.financial_simulation")

# Stamped on every persisted run. Bump it whenever prompts or aggregation math
# change: runs produced by different engine versions are not comparable, and the
# track-record evaluator has to be able to segment them. WS4 rewrote the market
# maker and game theory prompts, so anything older than this is a different engine.
# phase3b-horizons pinned explicit horizons into the MM/GT prompts (short-term =
# next 1-2 daily closes, long-term = 1-2 weeks) — before that the LLM chose its
# own meaning of "short term" each day, so earlier biases answer a fuzzier question.
# phase3b-nullsent made the five sentiment fields nullable (a missing sentiment
# row now serializes as null instead of a fake-neutral 0.0) and taught every
# prompt to treat null as missing data — earlier runs saw invented neutrality.
# phase3c-newspaper (plan 014) put the day's distilled multi-source newspaper
# into the context, sliced per archetype — the personalities now read real,
# differentiated news instead of 3x120 chars of summary fragments, so earlier
# runs decided from materially thinner information.
SIMULATION_ENGINE_VERSION = "phase3c-newspaper"

# Provisional daily-sigma regime buckets (roadmap section 6). BTC's full-history
# daily sigma is ~2.2%, so these bracket "normal" around it. The M2 numeric
# engine should recalibrate them against measured data rather than inherit them.
LOW_VOL_THRESHOLD_PCT = 1.5
HIGH_VOL_THRESHOLD_PCT = 4.0

# Below this many closes there are too few log returns for any moment to mean
# anything (core.analytics.MIN_OBS_MOMENTS = 4 returns).
MIN_CLOSES_FOR_STATS = 5


def _classify_vol_regime(realized_vol_pct: float | None) -> str:
    if realized_vol_pct is None:
        return "unknown"
    if realized_vol_pct < LOW_VOL_THRESHOLD_PCT:
        return "low"
    if realized_vol_pct > HIGH_VOL_THRESHOLD_PCT:
        return "high"
    return "normal"


def _build_market_stats(closes: list[float]) -> ContextMarketStats | None:
    """Regime statistics for the lookback window, or None when it is too short."""
    if len(closes) < MIN_CLOSES_FOR_STATS:
        return None
    returns = log_returns(closes)
    if not returns:
        return None
    sigma = std_return(returns)
    realized_vol_pct = round(sigma * 100, 4) if sigma is not None else None
    kurtosis = excess_kurtosis(returns)
    return ContextMarketStats(
        realized_vol_pct=realized_vol_pct,
        excess_kurtosis=round(kurtosis, 4) if kurtosis is not None else None,
        n_observations=len(returns),
        vol_regime=_classify_vol_regime(realized_vol_pct),
    )


def build_simulation_context(
    snapshot: MarketSnapshot,
    newspaper_digest: dict[str, str | None] | None = None,
) -> SimulationContext:
    """Convert a MarketSnapshot into a SimulationContext for the simulation chain.

    ``newspaper_digest`` is the day's distilled paper (plan 014) — optional by
    design: the newspaper is enrichment, and its absence is disclosed as a
    warning, never faked or blocked on.
    """
    latest = snapshot.latest_price
    previous = snapshot.previous_price
    latest_sentiment = snapshot.latest_sentiment
    prediction = snapshot.prediction
    warnings: list[str] = []

    # None, not 0.0, when there is no sentiment row: zero is a measurement,
    # null is the absence of one. Prompts are told to treat null as missing.
    if latest_sentiment is None:
        warnings.append("No sentiment data available — sentiment fields are null")
    if newspaper_digest is None:
        warnings.append(
            "No newspaper digest available — personalities read summary news only"
        )
    if prediction is None:
        # The context's ml_prediction/ml_confidence fields are non-nullable, so
        # they read "NEUTRAL"/0.5 here. That is a placeholder, not a model call —
        # disclose it rather than let a downstream reader score it as one.
        warnings.append(
            "No XGBoost prediction available — ml_prediction/ml_confidence are "
            "placeholder defaults, not a model call"
        )
    sentiment_fields = {
        "overall_sentiment": latest_sentiment.overall_sentiment if latest_sentiment else None,
        "politics_sentiment": latest_sentiment.politics_sentiment if latest_sentiment else None,
        "fed_sentiment": latest_sentiment.fed_sentiment if latest_sentiment else None,
        "trader_sentiment": latest_sentiment.trader_sentiment if latest_sentiment else None,
        "bitcoin_sentiment": latest_sentiment.bitcoin_sentiment if latest_sentiment else None,
    }

    if latest is None:
        warnings.append("No price data available")
        logger.warning(
            "degraded_simulation_context symbol=%s date=%s: %s",
            snapshot.symbol, snapshot.report_date, "; ".join(warnings),
        )
        return SimulationContext(
            symbol=snapshot.symbol,
            asset=symbol_to_asset(snapshot.symbol),
            simulation_date=snapshot.report_date,
            latest_price=0.0,
            price_change_24h_pct=0.0,
            price_change_7d_pct=0.0,
            volatility=0.0,
            **sentiment_fields,
            newspaper_digest=newspaper_digest,
            ml_prediction="NEUTRAL",
            ml_confidence=0.5,
            warnings=warnings,
        )

    price_change_7d = 0.0
    if previous and previous.close > 0:
        price_change_7d = ((latest.close - previous.close) / previous.close) * 100

    news_headlines: list[str] = []
    if snapshot.news:
        for item in snapshot.news[-3:]:
            snippet = item.content[:120].replace("\n", " ")
            news_headlines.append(snippet)

    # The personality prompts already document rsi and market regime; until now
    # rsi was always null, so every archetype was told to ignore it.
    closes = [price.close for price in snapshot.prices]
    rsi = latest_rsi(closes)
    market_stats = _build_market_stats(closes)

    return SimulationContext(
        symbol=snapshot.symbol,
        asset=symbol_to_asset(snapshot.symbol),
        simulation_date=snapshot.report_date,
        latest_price=latest.close,
        price_change_24h_pct=latest.price_change_pct,
        price_change_7d_pct=round(price_change_7d, 2),
        volatility=latest.volatility,
        rsi=round(rsi, 2) if rsi is not None else None,
        market_stats=market_stats,
        **sentiment_fields,
        news_headlines=news_headlines,
        newspaper_digest=newspaper_digest,
        ml_prediction=prediction.predicted_direction.value if prediction else "NEUTRAL",
        ml_confidence=prediction.confidence if prediction else 0.5,
        warnings=warnings,
    )


def simulation_result_to_record(result: SimulationResult) -> SimulationRunRecord:
    """Flatten a completed run for storage. Pure mapping — no I/O, no new run_id reuse.

    Each call mints a fresh `run_id`, so persisting the same result twice writes two
    rows. That is intentional: the caller persists exactly once, right after the chain
    returns.
    """
    pressure = result.market_pressure
    return SimulationRunRecord(
        symbol=result.symbol,
        simulation_date=result.simulation_date,
        generated_at=result.generated_at,
        engine_version=SIMULATION_ENGINE_VERSION,
        final_short_term_bias=result.final_short_term_bias,
        final_medium_term_bias=result.final_medium_term_bias,
        final_confidence=result.final_confidence,
        total_buy_pressure=pressure.total_buy_pressure,
        total_sell_pressure=pressure.total_sell_pressure,
        total_hold_percentage=pressure.total_hold_percentage,
        weighted_capital_flow=pressure.weighted_capital_flow,
        dominant_emotion=pressure.dominant_emotion,
        net_market_bias=pressure.net_market_bias,
        herding_intensity=pressure.herding_intensity,
        herding_direction=pressure.herding_direction,
        capital_weighted_herding=pressure.capital_weighted_herding,
        ml_prediction=result.ml_prediction,
        ml_confidence=result.ml_confidence,
        latest_price=result.latest_price,
        payload=result.model_dump(mode="json"),
    )


async def persist_simulation_result(
    result: SimulationResult,
    store: IDataStore,
) -> SimulationRunRecord | None:
    """Append the run to the log. Returns the record, or None if the write failed.

    By the time this runs, the result has already cost real LLM money, so a database
    problem must never propagate — it is logged and reported, and the caller keeps the
    result it paid for.
    """
    record = simulation_result_to_record(result)
    try:
        await store.upsert_simulations([record])
    except Exception as exc:
        logger.warning(
            "simulation_persist_failed symbol=%s date=%s: %r — result not stored",
            result.symbol, result.simulation_date, exc,
        )
        return None
    logger.info(
        "simulation_persisted symbol=%s date=%s run_id=%s engine=%s",
        record.symbol, record.simulation_date, record.run_id, record.engine_version,
    )
    return record


class FinancialSimulationChain:
    """Runs the full market simulation pipeline from a MarketSnapshot."""

    def __init__(
        self,
        profiles: list[FinancialPersonalityProfile] | None = None,
    ) -> None:
        self._scenario_agent   = ScenarioGeneratorAgent()
        self._population_agent = PopulationSimulationAgent(profiles)
        self._market_maker     = MarketMakerAgent()
        self._game_theorist    = GameTheoristAgent()
        self._report_agent     = SimulationReportAgent()

    async def run(
        self,
        snapshot: MarketSnapshot,
        newspaper_digest: dict[str, str | None] | None = None,
    ) -> SimulationResult:
        """Run the full simulation pipeline from a MarketSnapshot.

        ``newspaper_digest`` (plan 014) is optional enrichment — the caller
        fetches/creates the day's paper via ``daily_newspaper_chain`` and passes
        its digest; ``None`` runs exactly as before with a disclosed warning.
        """
        warnings: list[str] = list(snapshot.warnings)

        logger.info(
            "simulation_chain_start symbol=%s date=%s newspaper=%s",
            snapshot.symbol, snapshot.report_date, newspaper_digest is not None,
        )

        context = build_simulation_context(snapshot, newspaper_digest=newspaper_digest)
        # Degraded-context disclosures (missing price/sentiment) must reach the
        # persisted result, not die inside the builder.
        warnings.extend(context.warnings)

        # Step 1: Generate scenarios first (used by personality agents)
        scenarios = await self._scenario_agent.run(context)
        context = context.model_copy(update={"scenarios": scenarios})

        # Step 2: Run all 6 personality agents in parallel
        market_pressure = await self._population_agent.run(context)

        # Step 3: Market maker first (game theorist depends on its output)
        market_maker = await self._market_maker.run(context, market_pressure)

        # Step 4: Game theorist uses market maker result
        game_theory = await self._game_theorist.run(context, market_pressure, market_maker)

        # Step 5: Compile final result
        result = await self._report_agent.run(
            context=context,
            market_pressure=market_pressure,
            scenarios=scenarios,
            game_theory=game_theory,
            market_maker=market_maker,
            warnings=warnings,
        )

        logger.info(
            "simulation_chain_done symbol=%s bias=%s confidence=%.2f",
            snapshot.symbol, result.final_short_term_bias, result.final_confidence,
        )
        return result
