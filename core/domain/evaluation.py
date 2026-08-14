"""Track-record evaluation DTOs — what the simulation predicted vs what happened.

A hit rate on its own is marketing. The number only carries information next to
the *baselines it has to beat* and the *sample size it was measured on*, which is
why ``TrackRecordReport`` refuses to report an accuracy figure without both.

Design constraints (mirrors ``core/analytics``):

* ``core/`` allows no third-party dependency beyond pydantic. Every statistic
  here is counting and division — no numpy.
* **Every rate is nullable.** Zero evaluated days means ``hit_rate is None``, not
  ``0.0``. A fabricated zero reads as "we were wrong every time" when the truth
  is "we have not been scored yet", and an empty confidence bucket reporting
  ``0.0`` accuracy would bend the calibration curve toward a lie.
* Counts of what was *excluded* are part of the report, not a log line. A reader
  cannot judge a hit rate without knowing how many runs were dropped for a
  mismatched engine version or a missing realized price.
"""
from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

# Confidence bucket edges. The last bucket is closed on the right so a
# perfectly-confident run (1.0) lands somewhere instead of falling off the end.
CONFIDENCE_BUCKET_EDGES: tuple[float, ...] = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)

# Below this many scored days, any rate is noise. The CLI prints a caveat and
# consumers (the WS5 Streamlit page) are expected to do the same.
MIN_CREDIBLE_SAMPLE = 30


class EvaluatedDay(BaseModel):
    """One scored run — the audit trail behind every aggregate in the report."""

    simulation_date: date
    run_id: UUID
    predicted: str          # "UP" | "DOWN" | "NEUTRAL" (mapped from the bias)
    predicted_bias: str     # "bullish" | "bearish" | "neutral" (as stored)
    realized: str           # "UP" | "DOWN" | "NEUTRAL"
    hit: bool
    confidence: float
    # None when the run had no XGBoost prediction to echo (the numeric engine
    # trains no model). Such days are dropped from the XGBoost baseline rather
    # than counted as a NEUTRAL call it never made.
    ml_prediction: str | None = None
    pct_change: float       # close-to-close % move over the horizon


class BiasBreakdown(BaseModel):
    """Accuracy conditioned on what the simulation actually said."""

    bias: str
    n: int = 0
    hits: int = 0
    hit_rate: float | None = None


class ConfidenceBucket(BaseModel):
    """One calibration bucket: does 80% confidence mean 80% accuracy?"""

    lower: float
    upper: float
    n: int = 0
    hits: int = 0
    observed_accuracy: float | None = None
    mean_confidence: float | None = None


class BaselineScores(BaseModel):
    """Reference hit rates on the *identical* evaluated day set.

    Scored over the same days as the simulation — a baseline measured on a
    different denominator is not a comparison.
    """

    xgboost: float | None = None
    always_up: float | None = None
    persistence: float | None = None
    # Persistence needs a prior realized day, so it can cover fewer days than
    # the others. Reported rather than silently absorbed.
    persistence_n: int = 0
    # XGBoost is scored only on days whose run actually echoed a prediction.
    # Numeric-engine rows carry none, so this is legitimately smaller than
    # `n_evaluated` — reported for the same reason `persistence_n` is.
    xgboost_n: int = 0


class TrackRecordReport(BaseModel):
    """Full evaluation of a symbol's stored simulation runs."""

    symbol: str
    horizon_days: int
    threshold_pct: float
    # Which stored verdict was scored: "short" = final_short_term_bias (defined as
    # the next 1-2 daily closes), "medium" = final_medium_term_bias (~1 week).
    # A report only makes sense when the horizon matches the bias it scores.
    bias_field: str = "short"
    engine_versions: list[str] = Field(default_factory=list)
    latest_run_only: bool = True

    # ── Provenance: how the evaluated set was narrowed ───────────────────────
    n_runs_available: int = 0
    n_runs_excluded_by_engine: int = 0
    n_runs_superseded: int = 0          # older runs of a day dropped by E4
    n_skipped_no_realized_price: int = 0
    n_evaluated: int = 0

    # ── Results (None until there is something to measure) ───────────────────
    hit_rate: float | None = None
    # Excludes days whose realized direction was NEUTRAL: a flat market would
    # otherwise flatter a permanently-neutral forecaster.
    directional_hit_rate: float | None = None
    n_directional: int = 0

    bias_breakdown: list[BiasBreakdown] = Field(default_factory=list)
    calibration: list[ConfidenceBucket] = Field(default_factory=list)
    baselines: BaselineScores = Field(default_factory=BaselineScores)
    days: list[EvaluatedDay] = Field(default_factory=list)

    @property
    def is_statistically_credible(self) -> bool:
        """False while the sample is too small for the hit rate to mean anything."""
        return self.n_evaluated >= MIN_CREDIBLE_SAMPLE


class WeeklyDayRow(BaseModel):
    """One day of the week as the weekly digest presents it.

    Unlike ``EvaluatedDay`` this carries *both* stored biases side by side, and
    its outcome fields stay ``None`` until the market has realized them — the
    digest for the current week is expected to contain pending rows.
    """

    simulation_date: date
    short_bias: str
    medium_bias: str
    confidence: float
    next_day_pct: float | None = None       # close-to-close move the day after
    next_day_realized: str | None = None    # UP | DOWN | NEUTRAL once known
    short_hit: bool | None = None


class WeeklyDigest(BaseModel):
    """A seven-day evaluation window over one engine's stored runs.

    The weekly process: daily runs keep collecting data; once a week this digest
    scores the week that just closed. Short-term verdicts are judged day by day
    at a 1-day horizon; medium-term verdicts at a 7-day horizon (so the current
    week's medium calls resolve in next week's digest — reported as pending, not
    dropped). Both embedded reports inherit every honesty policy of
    ``TrackRecordReport``: same baselines, same nullable rates, same exclusion
    accounting.
    """

    symbol: str
    week_start: date
    week_end: date
    engine_version: str | None = None
    days: list[WeeklyDayRow] = Field(default_factory=list)
    n_missed_days: int = 0                  # calendar days in the window with no run

    # Realized move of the week itself: close(week_end) vs close(week_start).
    week_pct: float | None = None
    week_realized: str | None = None

    # Week-scoped scoring (only this week's runs).
    short_report: TrackRecordReport | None = None
    medium_report: TrackRecordReport | None = None
