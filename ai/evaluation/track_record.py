"""Scores stored simulation runs against what the market actually did.

Pure, in-memory, and free: it takes already-fetched records and prices, performs
no database or LLM I/O, and is therefore equally usable from the ``evaluate`` CLI,
the Streamlit track-record page, and a unit test built on synthetic fixtures.

The scoring model after the 2026-08-15 reset: the simulation said X, the
market then did Y. One policy stops the number from flattering itself —
**one run per day**: the run log is append-only, so a day can hold several
runs; the default keeps the latest and counts the rest as superseded.

Direction banding uses ``DIRECTION_THRESHOLD_PCT`` (±1.0%), the single
UP/DOWN/NEUTRAL rule shared by the evaluator and the weekly digest.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta

from core.domain.entities import DailyPrice
from core.domain.evaluation import (
    CONFIDENCE_BUCKET_EDGES,
    MIN_MINORITY_SHARE,
    MIN_VARIANCE_SAMPLE,
    ArchetypeVariance,
    BiasBreakdown,
    ConfidenceBucket,
    EvaluatedDay,
    SignalVariance,
    TrackRecordReport,
)
from core.domain.simulation_record import SimulationRunRecord

# UP/DOWN band edge in percent: a move inside +/-1.0% is NEUTRAL.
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


def _degenerate(dominant_share: float, n: int) -> bool | None:
    """Is a spread effectively constant? None while the sample is too small."""
    if n < MIN_VARIANCE_SAMPLE:
        return None
    return (1.0 - dominant_share) < MIN_MINORITY_SHARE


def _signal_variance(field_name: str, values: list[str]) -> SignalVariance:
    """Spread of one verdict field across the scored runs.

    Counting only. Blank and whitespace-only labels are dropped rather than
    counted as a value of their own — an unset field is missing data, not a
    fourth bias.
    """
    cleaned = [v.strip().lower() for v in values if v and v.strip()]
    if not cleaned:
        return SignalVariance(field_name=field_name)

    counts = Counter(cleaned)
    dominant_value, dominant_n = counts.most_common(1)[0]
    share = dominant_n / len(cleaned)
    return SignalVariance(
        field_name=field_name,
        n=len(cleaned),
        distinct_values=len(counts),
        dominant_value=dominant_value,
        dominant_share=share,
        is_degenerate=_degenerate(share, len(cleaned)),
    )


def _archetype_variance(records: list[SimulationRunRecord]) -> list[ArchetypeVariance]:
    """Per-cohort action spread, read out of each run's stored payload.

    ``payload`` is a plain dict by design (``core`` may not import ``ai``), so
    every hop is defensive: a run written before the decisions were persisted, or
    one whose payload was truncated, contributes nothing instead of raising. The
    cohorts are reported in first-seen order so the list is stable across runs.
    """
    actions: dict[str, list[str]] = defaultdict(list)
    for record in records:
        pressure = record.payload.get("market_pressure") or {}
        for decision in pressure.get("decisions") or []:
            if not isinstance(decision, dict):
                continue
            archetype = decision.get("personality_type")
            action = decision.get("action")
            if not archetype or not action:
                continue
            actions[str(archetype)].append(str(action).strip().upper())

    variances: list[ArchetypeVariance] = []
    for archetype, taken in actions.items():
        counts = Counter(taken)
        dominant_action, dominant_n = counts.most_common(1)[0]
        share = dominant_n / len(taken)
        variances.append(
            ArchetypeVariance(
                archetype=archetype,
                n=len(taken),
                distinct_actions=len(counts),
                dominant_action=dominant_action,
                dominant_share=share,
                is_degenerate=_degenerate(share, len(taken)),
            )
        )
    return variances


def evaluate_track_record(
    simulations: list[SimulationRunRecord],
    prices: list[DailyPrice],
    horizon_days: int = 1,
    threshold_pct: float | None = None,
    latest_run_only: bool = True,
    bias_field: str = "short",
) -> TrackRecordReport:
    """Score simulation runs against realized price moves.

    Args:
        simulations: stored runs, any order. Only `symbol` consistency is assumed.
        prices: daily closes covering the evaluated days *and* their horizons.
        horizon_days: how many days forward the verdict is judged over.
        threshold_pct: UP/DOWN band edge; defaults to `DIRECTION_THRESHOLD_PCT` (1.0%).
        latest_run_only: keep one run per day (the latest).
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
    scored = list(simulations)

    # ── One run per day ──────────────────────────────────────────────────────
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

    return TrackRecordReport(
        symbol=symbol,
        horizon_days=horizon_days,
        threshold_pct=threshold,
        bias_field=bias_field,
        latest_run_only=latest_run_only,
        n_runs_available=n_available,
        n_runs_superseded=n_superseded,
        n_skipped_no_realized_price=n_skipped,
        n_evaluated=n_evaluated,
        hit_rate=_rate(hits, n_evaluated),
        directional_hit_rate=_rate(directional_hits, len(directional)),
        n_directional=len(directional),
        bias_breakdown=bias_breakdown,
        calibration=buckets,
        days=days,
        # Measured over the runs that survived deduplication, not only the ones
        # a realized price could score: a verdict that never varies is degenerate
        # whether or not the market has caught up to it yet.
        bias_variance=_signal_variance(
            f"final_{bias_field}_term_bias",
            [
                (
                    record.final_medium_term_bias
                    if bias_field == "medium"
                    else record.final_short_term_bias
                )
                for record in scored
            ],
        ),
        archetype_variance=_archetype_variance(scored),
    )
