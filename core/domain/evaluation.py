"""Track-record evaluation DTOs — what the simulation predicted vs what happened.

The scoring model after the 2026-08-15 reset is deliberately plain: the
simulation said X, the market then did Y. No baseline models, no engine
segmentation — just verdicts against realized closes, with the denominator
always printed and every rate nullable.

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

# Below this many runs, a field's spread cannot be judged either way, so the
# degeneracy verdict stays None rather than accusing a young track record.
MIN_VARIANCE_SAMPLE = 5

# A field whose minority values hold less than this share is treated as
# constant. Constancy is invisible to a hit rate: a predictor that never varies
# scores exactly the base rate of whatever it names, so it looks like skill.
# Runs 2026-08-15..28 emitted "bullish" 12 times out of 12 and, on a raw
# next-day sign count, scored 64% — which was precisely the window's up-day
# rate, i.e. the score a coin stuck on "up" would have posted. (Under this
# module's own +/-1% banding the same runs score 36.4%; the point holds either
# way, because neither number is measuring the model.)
MIN_MINORITY_SHARE = 0.20


class EvaluatedDay(BaseModel):
    """One scored run — the audit trail behind every aggregate in the report."""

    simulation_date: date
    run_id: UUID
    predicted: str          # "UP" | "DOWN" | "NEUTRAL" (mapped from the bias)
    predicted_bias: str     # "bullish" | "bearish" | "neutral" (as stored)
    realized: str           # "UP" | "DOWN" | "NEUTRAL"
    hit: bool
    confidence: float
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


class SignalVariance(BaseModel):
    """How much a verdict field actually moved across the evaluated runs.

    This travels beside the hit rate for the same reason the exclusion counts do:
    a rate cannot be read without it. A field pinned to one value is not a
    forecaster that happened to be right at the base rate — it is a constant, and
    no amount of accuracy makes it informative.

    ``is_degenerate`` is nullable by contract (rule 11): under
    ``MIN_VARIANCE_SAMPLE`` runs there is nothing to judge, and a fabricated
    ``False`` would read as a clean bill of health.
    """

    field_name: str
    n: int = 0
    distinct_values: int = 0
    dominant_value: str | None = None
    dominant_share: float | None = None     # None until there is a run to share
    is_degenerate: bool | None = None       # None while the sample is too small


class ArchetypeVariance(BaseModel):
    """One cohort's action spread across the evaluated runs.

    A personality agent that emits a single action every run has stopped
    responding to its inputs, whatever the market did. That is a broken cohort,
    and it is invisible in the aggregate pressure it feeds.
    """

    archetype: str
    n: int = 0
    distinct_actions: int = 0
    dominant_action: str | None = None
    dominant_share: float | None = None
    is_degenerate: bool | None = None


class TrackRecordReport(BaseModel):
    """Full evaluation of a symbol's stored simulation runs."""

    symbol: str
    horizon_days: int
    threshold_pct: float
    # Which stored verdict was scored: "short" = final_short_term_bias (defined as
    # the next 1-2 daily closes), "medium" = final_medium_term_bias (~1 week).
    # A report only makes sense when the horizon matches the bias it scores.
    bias_field: str = "short"
    latest_run_only: bool = True

    # ── Provenance: how the evaluated set was narrowed ───────────────────────
    n_runs_available: int = 0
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
    days: list[EvaluatedDay] = Field(default_factory=list)

    # ── Degeneracy: does anything here actually vary? ────────────────────────
    bias_variance: SignalVariance | None = None
    archetype_variance: list[ArchetypeVariance] = Field(default_factory=list)

    @property
    def is_statistically_credible(self) -> bool:
        """False while the sample is too small for the hit rate to mean anything."""
        return self.n_evaluated >= MIN_CREDIBLE_SAMPLE

    @property
    def is_degenerate(self) -> bool:
        """True when the scored verdict never meaningfully varied.

        A degenerate report's ``hit_rate`` is a base rate wearing a forecast's
        clothes. Callers that print one must print this too.
        """
        return bool(self.bias_variance and self.bias_variance.is_degenerate)

    @property
    def degenerate_archetypes(self) -> list[str]:
        """Cohorts that emitted effectively one action across the evaluated runs."""
        return [a.archetype for a in self.archetype_variance if a.is_degenerate]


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
    ``TrackRecordReport``: same nullable rates, same exclusion accounting.
    """

    symbol: str
    week_start: date
    week_end: date
    days: list[WeeklyDayRow] = Field(default_factory=list)
    n_missed_days: int = 0                  # calendar days in the window with no run

    # Realized move of the week itself: close(week_end) vs close(week_start).
    week_pct: float | None = None
    week_realized: str | None = None

    # Week-scoped scoring (only this week's runs).
    short_report: TrackRecordReport | None = None
    medium_report: TrackRecordReport | None = None
