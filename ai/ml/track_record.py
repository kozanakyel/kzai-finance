"""Scores stored simulation runs against what the market actually did.

Pure, in-memory, and free: it takes already-fetched records and prices, performs
no database or LLM I/O, and is therefore equally usable from the ``evaluate`` CLI,
the Streamlit track-record page, and a unit test built on synthetic fixtures.

Three policies do the real work here, and each exists to stop the number from
flattering itself:

1. **Engine segmentation.** Prompt and aggregation changes make runs from
   different ``engine_version`` values incomparable. By default only the newest
   engine present is scored, and the excluded count is reported rather than
   quietly dropped.
2. **One run per day.** The run log is append-only, so a day can hold several
   runs — and in practice they disagree. Scoring all of them lets a day vote
   twice; the default keeps the latest run (what we published last) and counts
   the rest as superseded.
3. **Baselines on the identical day set.** A hit rate is meaningless without
   something to beat. XGBoost, always-UP and persistence are scored over exactly
   the days the simulation was scored on.

Direction banding uses ``DIRECTION_THRESHOLD_PCT`` (±1.0%), the single
UP/DOWN/NEUTRAL rule shared by the evaluator and the weekly digest.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from core.domain.entities import DailyPrice
from core.domain.evaluation import (
    CONFIDENCE_BUCKET_EDGES,
    BaselineScores,
    BiasBreakdown,
    ConfidenceBucket,
    EvaluatedDay,
    TrackRecordReport,
)
from core.domain.simulation_record import SimulationRunRecord

# UP/DOWN band edge in percent: a move inside +/-1.0% is NEUTRAL. Inherited
# from the removed XGBoost feature engineering, which used the same band for
# its training labels.
DIRECTION_THRESHOLD_PCT = 1.0

# The simulation speaks in biases; the market realizes directions.
BIAS_TO_DIRECTION: dict[str, str] = {
    "bullish": "UP",
    "bearish": "DOWN",
    "neutral": "NEUTRAL",
}

BIAS_ORDER: tuple[str, ...] = ("bullish", "bearish", "neutral")


def band_direction(pct_change: float, threshold_pct: float) -> str:
    """UP / DOWN / NEUTRAL banding at the shared ±threshold rule."""
    if pct_change > threshold_pct:
        return "UP"
    if pct_change < -threshold_pct:
        return "DOWN"
    return "NEUTRAL"


def _confidence_bucket_index(confidence: float) -> int:
    """Index into CONFIDENCE_BUCKET_EDGES; the top bucket is closed on the right."""
    n_buckets = len(CONFIDENCE_BUCKET_EDGES) - 1
    width = 1.0 / n_buckets
    return min(int(max(confidence, 0.0) / width), n_buckets - 1)


def _rate(hits: int, n: int) -> float | None:
    """Nullable rate — an unmeasured rate is None, never 0.0."""
    return hits / n if n else None


def _newest_engine_version(simulations: list[SimulationRunRecord]) -> str | None:
    """The engine version of the most recently generated run."""
    if not simulations:
        return None
    return max(simulations, key=lambda r: r.generated_at).engine_version


def evaluate_track_record(
    simulations: list[SimulationRunRecord],
    prices: list[DailyPrice],
    horizon_days: int = 1,
    threshold_pct: float | None = None,
    latest_run_only: bool = True,
    engine_version: str | None = None,
    all_engines: bool = False,
    bias_field: str = "short",
) -> TrackRecordReport:
    """Score simulation runs against realized price moves.

    Args:
        simulations: stored runs, any order. Only `symbol` consistency is assumed.
        prices: daily closes covering the evaluated days *and* their horizons.
        horizon_days: how many days forward the verdict is judged over.
        threshold_pct: UP/DOWN band edge; defaults to `DIRECTION_THRESHOLD_PCT` (1.0%).
        latest_run_only: keep one run per day (the latest). See policy 2 above.
        engine_version: pin a specific engine. None means "the newest present".
        all_engines: score every engine together. Incomparable by construction —
            the caller is expected to warn.
        bias_field: which stored verdict to score — "short" (final_short_term_bias,
            the next 1-2 daily closes; judge at horizon_days=1) or "medium"
            (final_medium_term_bias, ~1 week; judge at horizon_days=7). The caller
            picks a horizon that matches the question the bias answered.

    Returns a report whose rates are None wherever nothing could be measured.
    """
    if bias_field not in ("short", "medium"):
        raise ValueError(f"bias_field must be 'short' or 'medium', got {bias_field!r}")
    threshold = (
        DIRECTION_THRESHOLD_PCT if threshold_pct is None else threshold_pct
    )
    symbol = simulations[0].symbol if simulations else ""
    n_available = len(simulations)

    # ── Policy 1: engine segmentation ────────────────────────────────────────
    target_engine = engine_version or _newest_engine_version(simulations)
    if all_engines:
        scored = list(simulations)
    else:
        scored = [r for r in simulations if r.engine_version == target_engine]
    n_excluded_by_engine = n_available - len(scored)

    # ── Policy 2: one run per day ────────────────────────────────────────────
    n_superseded = 0
    if latest_run_only:
        by_date: dict[object, SimulationRunRecord] = {}
        for record in scored:
            current = by_date.get(record.simulation_date)
            if current is None or record.generated_at > current.generated_at:
                by_date[record.simulation_date] = record
        n_superseded = len(scored) - len(by_date)
        scored = list(by_date.values())
    scored.sort(key=lambda r: (r.simulation_date, r.generated_at))

    close_by_date = {p.date: p.close for p in prices}

    # ── Score each run ───────────────────────────────────────────────────────
    days: list[EvaluatedDay] = []
    n_skipped = 0
    for record in scored:
        anchor = close_by_date.get(record.simulation_date)
        if anchor is None:
            # The run stored what it saw; fall back to it rather than dropping a
            # scoreable day just because the price row is absent.
            anchor = record.latest_price or None
        future = close_by_date.get(record.simulation_date + timedelta(days=horizon_days))
        if not anchor or future is None:
            n_skipped += 1
            continue

        pct_change = (future - anchor) / anchor * 100
        realized = band_direction(pct_change, threshold)
        stored_bias = (
            record.final_medium_term_bias
            if bias_field == "medium"
            else record.final_short_term_bias
        )
        predicted = BIAS_TO_DIRECTION.get(stored_bias.strip().lower(), "NEUTRAL")
        days.append(
            EvaluatedDay(
                simulation_date=record.simulation_date,
                run_id=record.run_id,
                predicted=predicted,
                predicted_bias=stored_bias,
                realized=realized,
                hit=predicted == realized,
                confidence=record.final_confidence,
                ml_prediction=record.ml_prediction,
                pct_change=pct_change,
            )
        )

    # ── Aggregates ───────────────────────────────────────────────────────────
    n_evaluated = len(days)
    hits = sum(1 for d in days if d.hit)
    directional = [d for d in days if d.realized != "NEUTRAL"]
    directional_hits = sum(1 for d in directional if d.hit)

    grouped: dict[str, list[EvaluatedDay]] = defaultdict(list)
    for day in days:
        grouped[day.predicted_bias.strip().lower()].append(day)
    bias_breakdown = [
        BiasBreakdown(
            bias=bias,
            n=len(grouped.get(bias, [])),
            hits=sum(1 for d in grouped.get(bias, []) if d.hit),
            hit_rate=_rate(
                sum(1 for d in grouped.get(bias, []) if d.hit), len(grouped.get(bias, []))
            ),
        )
        for bias in BIAS_ORDER
    ]

    buckets: list[ConfidenceBucket] = []
    for index in range(len(CONFIDENCE_BUCKET_EDGES) - 1):
        members = [d for d in days if _confidence_bucket_index(d.confidence) == index]
        bucket_hits = sum(1 for d in members if d.hit)
        buckets.append(
            ConfidenceBucket(
                lower=CONFIDENCE_BUCKET_EDGES[index],
                upper=CONFIDENCE_BUCKET_EDGES[index + 1],
                n=len(members),
                hits=bucket_hits,
                observed_accuracy=_rate(bucket_hits, len(members)),
                mean_confidence=(
                    sum(d.confidence for d in members) / len(members) if members else None
                ),
            )
        )

    baselines = _score_baselines(days, close_by_date, horizon_days, threshold)

    return TrackRecordReport(
        symbol=symbol,
        horizon_days=horizon_days,
        threshold_pct=threshold,
        bias_field=bias_field,
        engine_versions=sorted({r.engine_version for r in scored}),
        latest_run_only=latest_run_only,
        n_runs_available=n_available,
        n_runs_excluded_by_engine=n_excluded_by_engine,
        n_runs_superseded=n_superseded,
        n_skipped_no_realized_price=n_skipped,
        n_evaluated=n_evaluated,
        hit_rate=_rate(hits, n_evaluated),
        directional_hit_rate=_rate(directional_hits, len(directional)),
        n_directional=len(directional),
        bias_breakdown=bias_breakdown,
        calibration=buckets,
        baselines=baselines,
        days=days,
    )


def _score_baselines(
    days: list[EvaluatedDay],
    close_by_date: dict,
    horizon_days: int,
    threshold: float,
) -> BaselineScores:
    """Three reference forecasters, scored on exactly the days above.

    * **XGBoost** — the `ml_prediction` echoed onto the row when the run was made.
      Scored only over days that carry one: a run with no prediction to echo
      stores NULL, and counting NULL as a NEUTRAL call would measure the row's
      own default instead of the model. The covered day count is reported as
      `xgboost_n`.
    * **always-UP** — the null hypothesis of a bull market.
    * **persistence** — the naive forecast: the next move repeats the last one.
      It needs the close one horizon *before* the evaluated day, so it can cover
      fewer days than the others; that shortfall is reported, not hidden.
    """
    if not days:
        return BaselineScores()

    ml_days = [d for d in days if d.ml_prediction is not None]
    ml_hits = sum(1 for d in ml_days if d.ml_prediction.strip().upper() == d.realized)
    up_hits = sum(1 for d in days if d.realized == "UP")

    persistence_hits = 0
    persistence_n = 0
    for day in days:
        anchor = close_by_date.get(day.simulation_date)
        previous = close_by_date.get(day.simulation_date - timedelta(days=horizon_days))
        if anchor is None or previous is None or not previous:
            continue
        last_move = band_direction((anchor - previous) / previous * 100, threshold)
        persistence_n += 1
        if last_move == day.realized:
            persistence_hits += 1

    return BaselineScores(
        xgboost=_rate(ml_hits, len(ml_days)),
        always_up=_rate(up_hits, len(days)),
        persistence=_rate(persistence_hits, persistence_n),
        persistence_n=persistence_n,
        xgboost_n=len(ml_days),
    )
