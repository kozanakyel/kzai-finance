"""Customer behavioral report chain (plan 011).

DB rows → ``CustomerReportBundle`` → pre-computed facts → one narrative LLM
call (EN canonical; optional translation call for tr/de) → charts + PDF.

Everything numeric is computed here in plain Python from persisted records —
the LLM only writes prose around figures it was handed (see
``customer_narrative_prompt.py``). Base cost of a report is $0 + 1 narrative
call; browsing existing artifacts costs nothing.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, Field

from ai.chains.engine_forecast_chain import ENGINE_FORECAST_VERSION
from ai.chains.financial_simulation_chain import SIMULATION_ENGINE_VERSION
from ai.ml.track_record import evaluate_track_record
from ai.schemas.reporting.customer_narrative import CustomerNarrative
from core.domain.customer_report import REPORT_LANGUAGES, CustomerReportBundle
from core.domain.evaluation import TrackRecordReport
from core.domain.repositories import IDataStore
from core.domain.simulation_record import SimulationRunRecord
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.customer_report")

DEFAULT_PRICE_WINDOW_DAYS = 90
DEFAULT_HISTORY_DAYS = 30


def _one_run_per_day(runs: list[SimulationRunRecord]) -> list[SimulationRunRecord]:
    """Latest ``generated_at`` wins per day (append-only log stores re-runs)."""
    by_day: dict[date, SimulationRunRecord] = {}
    for run in runs:
        held = by_day.get(run.simulation_date)
        if held is None or run.generated_at > held.generated_at:
            by_day[run.simulation_date] = run
    return [by_day[d] for d in sorted(by_day)]


async def build_customer_bundle(
    store: IDataStore,
    symbol: str,
    *,
    price_window_days: int = DEFAULT_PRICE_WINDOW_DAYS,
    history_days: int = DEFAULT_HISTORY_DAYS,
) -> CustomerReportBundle:
    """Read everything the report needs. Pure reads — $0, no LLM, no engine."""
    missing: list[str] = []

    prices = sorted(await store.fetch_all_prices(symbol), key=lambda p: p.date)
    sims = await store.fetch_all_simulations(symbol)

    llm_runs = _one_run_per_day(
        [r for r in sims if r.engine_version == SIMULATION_ENGINE_VERSION]
    )
    engine_runs = _one_run_per_day(
        [r for r in sims if r.engine_version == ENGINE_FORECAST_VERSION]
    )

    simulation_run = llm_runs[-1] if llm_runs else None
    engine_run = engine_runs[-1] if engine_runs else None
    if simulation_run is None:
        missing.append("llm_simulation")
    if engine_run is None:
        missing.append("numeric_engine")

    calibration = await store.fetch_latest_met_calibration(symbol)
    if calibration is None:
        missing.append("calibration")

    if simulation_run is not None:
        report_date = simulation_run.simulation_date
    elif engine_run is not None:
        report_date = engine_run.simulation_date
    elif prices:
        report_date = prices[-1].date
    else:
        report_date = date.today()

    sentiments = await store.fetch_sentiments(
        symbol, report_date - timedelta(days=14), report_date
    )
    latest_sentiment = sorted(sentiments, key=lambda s: s.date)[-1] if sentiments else None
    if latest_sentiment is None:
        missing.append("sentiment")
    if not prices:
        missing.append("prices")

    def _track(engine_version: str) -> TrackRecordReport | None:
        try:
            return evaluate_track_record(sims, prices, engine_version=engine_version)
        except Exception as exc:  # a broken evaluation must not sink the report
            logger.warning("track_record failed for %s: %r", engine_version, exc)
            return None

    llm_track = _track(SIMULATION_ENGINE_VERSION) if llm_runs else None
    engine_track = _track(ENGINE_FORECAST_VERSION) if engine_runs else None
    if llm_track is None and engine_track is None:
        missing.append("track_record")

    return CustomerReportBundle(
        symbol=symbol,
        report_date=report_date,
        simulation_run=simulation_run,
        engine_run=engine_run,
        recent_llm_runs=llm_runs[-history_days:],
        recent_engine_runs=engine_runs[-history_days:],
        calibration=calibration,
        prices=prices[-price_window_days:],
        latest_sentiment=latest_sentiment,
        llm_track_record=llm_track,
        engine_track_record=engine_track,
        missing=missing,
    )


# ── Facts for the narrative prompt (pure) ────────────────────────────────────


def _r(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(float(value), digits)


def _pct_change(closes: list[float], days_back: int) -> float | None:
    if len(closes) <= days_back or closes[-1 - days_back] == 0:
        return None
    return (closes[-1] / closes[-1 - days_back] - 1.0) * 100.0


def _track_summary(track: TrackRecordReport | None) -> dict | None:
    if track is None:
        return None
    return {
        "hit_rate": _r(track.hit_rate, 3),
        "directional_hit_rate": _r(track.directional_hit_rate, 3),
        "n_evaluated": track.n_evaluated,
        "n_runs_available": track.n_runs_available,
        "n_skipped_no_realized_price": track.n_skipped_no_realized_price,
        "horizon_days": track.horizon_days,
        "baselines": {
            "xgboost": _r(track.baselines.xgboost, 3),
            "always_up": _r(track.baselines.always_up, 3),
            "persistence": _r(track.baselines.persistence, 3),
            "persistence_n": track.baselines.persistence_n,
            "xgboost_n": track.baselines.xgboost_n,
        },
        "statistically_credible": track.is_statistically_credible,
    }


def narrative_facts(bundle: CustomerReportBundle) -> dict:
    """Every number the narrative may mention, pre-computed from the bundle."""
    closes = [p.close for p in bundle.prices]
    latest_bar = bundle.prices[-1] if bundle.prices else None

    facts: dict = {
        "symbol": bundle.symbol,
        "report_date": bundle.report_date.isoformat(),
        "price": {
            "latest_close": _r(latest_bar.close) if latest_bar else None,
            "change_1d_pct": _r(latest_bar.price_change_pct) if latest_bar else None,
            "change_7d_pct": _r(_pct_change(closes, 7)),
            "change_30d_pct": _r(_pct_change(closes, 30)),
            "intraday_range_pct_latest_bar": _r(latest_bar.volatility) if latest_bar else None,
        },
        "missing": list(bundle.missing),
    }

    sent = bundle.latest_sentiment
    facts["sentiment"] = (
        {
            "overall": _r(sent.overall_sentiment),
            "politics": _r(sent.politics_sentiment),
            "fed": _r(sent.fed_sentiment),
            "trader": _r(sent.trader_sentiment),
            "bitcoin": _r(sent.bitcoin_sentiment),
            "analyst_explanation": sent.explanation or None,
        }
        if sent is not None
        else None
    )

    run = bundle.simulation_run
    if run is not None:
        payload = run.payload or {}
        mm = payload.get("market_maker") or {}
        gt = payload.get("game_theory") or {}
        scenario_set = payload.get("scenarios") or {}
        facts["llm_simulation"] = {
            "short_term_bias": run.final_short_term_bias,
            "medium_term_bias": run.final_medium_term_bias,
            "confidence": _r(run.final_confidence),
            "buy_pressure": _r(run.total_buy_pressure),
            "sell_pressure": _r(run.total_sell_pressure),
            "hold_pct": _r(run.total_hold_percentage),
            "dominant_emotion": run.dominant_emotion,
            "herding_intensity": _r(run.herding_intensity),
            "herding_direction": _r(run.herding_direction),
            "capital_weighted_herding": _r(run.capital_weighted_herding),
            "market_maker": {
                "short_term_bias": mm.get("short_term_bias", "neutral"),
                "preferred_strategy": mm.get("preferred_strategy", ""),
                "liquidity_hunt_zone": mm.get("liquidity_hunt_zone", ""),
                "crowded_side": mm.get("crowded_side", "unknown"),
                "utility_score": _r(mm.get("utility_score")),
                "risk_to_strategy": mm.get("risk_to_strategy", ""),
            },
            "game_theory": {
                "trap_type": gt.get("trap_type", "none"),
                "trap_probability": _r(gt.get("trap_probability")),
                "dominant_group": gt.get("dominant_group", ""),
                "payoff_summary": gt.get("payoff_summary", ""),
                "strategic_interpretation": gt.get("strategic_interpretation", ""),
                "medium_term_risk": gt.get("medium_term_risk", "medium"),
            },
            "scenarios": [
                {
                    "type": s.get("scenario_type", ""),
                    "probability": _r(s.get("probability")),
                    "price_target_pct": _r(s.get("price_target_pct")),
                    "key_catalyst": s.get("key_catalyst", ""),
                    "invalidation_condition": s.get("invalidation_condition", ""),
                }
                for s in (scenario_set.get("scenarios") or [])[:4]
            ],
            "invalidation_condition": payload.get("invalidation_condition", ""),
            "risk_warning": payload.get("risk_warning", ""),
        }
        facts["ml_prediction"] = (
            {
                "direction": run.ml_prediction,
                "confidence": _r(run.ml_confidence),
            }
            if run.ml_prediction is not None
            else None
        )
    else:
        facts["llm_simulation"] = None
        facts["ml_prediction"] = None

    eng = bundle.engine_run
    if eng is not None:
        payload = eng.payload or {}
        short = payload.get("short") or {}
        medium = payload.get("medium") or {}
        facts["numeric_engine"] = {
            "direction": short.get("direction", eng.final_short_term_bias),
            "confidence": _r(short.get("confidence", eng.final_confidence)),
            "n_replications": short.get("n_replications", payload.get("replications")),
            "medium_direction": medium.get("direction", eng.final_medium_term_bias),
            "theta_source": payload.get("theta_source", "unknown"),
        }
    else:
        facts["numeric_engine"] = None

    cal = bundle.calibration
    facts["calibration"] = (
        {
            "verdict": cal.verdict,
            "calibration_date": cal.calibration_date.isoformat(),
            "best_fitness": _r(cal.best_fitness, 4),
            "default_fitness": _r(cal.default_fitness, 4),
            "calibrated_oos_fitness": _r(cal.calibrated_oos_fitness, 4),
            "default_oos_fitness": _r(cal.default_oos_fitness, 4),
        }
        if cal is not None
        else None
    )

    tracks = [t for t in (bundle.llm_track_record, bundle.engine_track_record) if t]
    facts["track_record"] = {
        "llm": _track_summary(bundle.llm_track_record),
        "engine": _track_summary(bundle.engine_track_record),
        "small_sample_caveat": any(not t.is_statistically_credible for t in tracks)
        or not tracks,
    }
    return facts


# ── Full generation (the only paid path) ─────────────────────────────────────


class CustomerReportArtifacts(BaseModel):
    """Where one generated report landed on disk."""

    symbol: str
    report_date: date
    language: str
    pdf_path: Path
    manifest_path: Path
    chart_paths: list[Path] = Field(default_factory=list)
    narrative_fallback: bool = False
    llm_calls: int = 0


async def generate_customer_report(
    store: IDataStore,
    symbol: str,
    language: str = "en",
    *,
    output_root: Path | None = None,
    narrative_agent=None,
    translation_service=None,
) -> CustomerReportArtifacts:
    """Bundle → narrative (1 LLM call; +1 for tr/de) → charts → PDF + manifest."""
    if language not in REPORT_LANGUAGES:
        raise ValueError(f"language must be one of {REPORT_LANGUAGES}, got {language!r}")

    # Heavy imports stay local so importing the chain never drags in matplotlib.
    from ai.agents.reporting.customer_narrative_agent import CustomerNarrativeAgent
    from infra.reporting.customer_chart_builder import CustomerChartBuilder
    from infra.reporting.customer_pdf_renderer import CustomerPdfRenderer

    bundle = await build_customer_bundle(store, symbol)
    facts = narrative_facts(bundle)

    agent = narrative_agent or CustomerNarrativeAgent()
    narrative: CustomerNarrative = await agent.run(facts)
    llm_calls = 0 if narrative.fallback else 1

    if language != "en":
        if translation_service is None:
            from ai.services.reporting.customer_report_translation_service import (
                CustomerReportTranslationService,
            )

            translation_service = CustomerReportTranslationService()
        narrative = await translation_service.execute(
            json.dumps(
                {"narrative": narrative.model_dump(), "target_language": language},
                ensure_ascii=False,
            )
        )
        if narrative.language == language:
            llm_calls += 1  # translation failure ships EN and costs nothing more

    out_dir = (
        (output_root or Path("outputs/customer_reports"))
        / bundle.symbol
        / bundle.report_date.isoformat()
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    charts = CustomerChartBuilder().build(bundle, out_dir)
    pdf_path = CustomerPdfRenderer().write(
        bundle, narrative, charts, out_dir, filename=f"report_{language}.pdf"
    )

    manifest = {
        "symbol": bundle.symbol,
        "report_date": bundle.report_date.isoformat(),
        "generated_at": bundle.generated_at.isoformat(),
        "language": narrative.language,
        "requested_language": language,
        "narrative_fallback": narrative.fallback,
        "llm_calls": llm_calls,
        "source_runs": {
            "llm_simulation": str(bundle.simulation_run.run_id) if bundle.simulation_run else None,
            "numeric_engine": str(bundle.engine_run.run_id) if bundle.engine_run else None,
            "calibration": str(bundle.calibration.run_id) if bundle.calibration else None,
        },
        "engine_versions": {
            "llm_simulation": SIMULATION_ENGINE_VERSION,
            "numeric_engine": ENGINE_FORECAST_VERSION,
        },
        "missing": bundle.missing,
        "pdf": str(pdf_path),
        "charts": [str(c.path) for c in charts],
    }
    manifest_path = out_dir / f"manifest_{language}.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    logger.info(
        "customer_report_done symbol=%s date=%s lang=%s llm_calls=%d fallback=%s",
        bundle.symbol,
        bundle.report_date,
        narrative.language,
        llm_calls,
        narrative.fallback,
    )
    return CustomerReportArtifacts(
        symbol=bundle.symbol,
        report_date=bundle.report_date,
        language=narrative.language,
        pdf_path=pdf_path,
        manifest_path=manifest_path,
        chart_paths=[c.path for c in charts],
        narrative_fallback=narrative.fallback,
        llm_calls=llm_calls,
    )
