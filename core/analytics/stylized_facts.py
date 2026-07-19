"""Stylized facts of financial return series — pure stdlib + pydantic.

A market simulation is only credible if the series it generates reproduces the
statistical fingerprints of the real market: fat tails, volatility clustering,
and near-zero linear autocorrelation of returns. This module computes those
fingerprints and scores the distance between two of them.

``stylized_facts_distance()`` has three consumers, and they must all use this
one implementation:

* **M1** — ``main.py metrics`` compares a recent window against full history.
* **M2** — the numeric population engine reports it as its *realism score*.
* **M3** — the genetic calibrator minimises it as its *fitness function*.

Design constraints:

* ``core/`` allows no third-party dependency beyond pydantic, so everything here
  is ``math`` and plain Python. At the sizes involved (a few hundred returns,
  20 lags) this is sub-millisecond. If the M3 GA ever becomes fitness-bound,
  add a numpy mirror under ``ai/engine/`` and pin it to this module's output
  with an equality test — ``core`` stays pure.
* Every metric is nullable. Short windows must never be papered over with a
  fabricated number: an unavailable metric is ``None`` and is recorded in
  ``StylizedFactsReport.skipped_metrics``.

Reference values measured on BTCUSDT daily closes over 400 bars (2026-07-19),
consistent across Binance, ccxt_kraken and yfinance:
``std_return ≈ 0.022``, ``excess_kurtosis ≈ 7.0``, ``acf_abs_1 ≈ 0.20``,
``acf_abs_5 ≈ 0.14``, ``hill_right ≈ 4.2``, ``hill_left ≈ 3.4``.
"""
from __future__ import annotations

import math

from pydantic import BaseModel, Field

# ── Guards (see docs/plans/001-stylized-facts-foundation.md, decision D5) ────

MIN_OBS_MOMENTS = 4        # below this, the 4th moment is meaningless
MIN_OBS_TAIL = 50          # below this, a Hill tail estimate is not credible
DEFAULT_ACF_LAGS: tuple[int, ...] = (1, 5, 10, 20)
VOL_CLUSTERING_MAX_LAG = 20
HILL_TAIL_FRACTION = 0.05  # k = max(5, floor(0.05 * n_tail))
HILL_MIN_K = 5
# Values within this relative distance of each other count as tied, so
# floating-point residue is never mistaken for signal.
RELATIVE_ZERO_TOLERANCE = 1e-9


# ── Basic series helpers ─────────────────────────────────────────────────────

def log_returns(prices: list[float]) -> list[float]:
    """Log returns r_t = ln(p_t / p_{t-1}); non-positive prices are skipped."""
    returns: list[float] = []
    for i in range(1, len(prices)):
        prev, curr = prices[i - 1], prices[i]
        if prev > 0 and curr > 0:
            returns.append(math.log(curr / prev))
    return returns


def mean_return(returns: list[float]) -> float | None:
    if not returns:
        return None
    return sum(returns) / len(returns)


def std_return(returns: list[float]) -> float | None:
    """Population standard deviation (divides by n, not n-1)."""
    if len(returns) < 2:
        return None
    mu = sum(returns) / len(returns)
    variance = sum((x - mu) ** 2 for x in returns) / len(returns)
    return math.sqrt(variance)


def excess_kurtosis(returns: list[float]) -> float | None:
    """E[(r-μ)^4] / σ^4 - 3. Zero for a normal distribution, ≫ 0 for markets."""
    n = len(returns)
    if n < MIN_OBS_MOMENTS:
        return None
    mu = sum(returns) / n
    variance = sum((x - mu) ** 2 for x in returns) / n
    if variance <= 0:
        return None
    fourth = sum((x - mu) ** 4 for x in returns) / n
    return fourth / (variance ** 2) - 3.0


def acf(series: list[float], lag: int) -> float | None:
    """Autocorrelation at ``lag`` (mean-adjusted, scaled by total variance).

    Standard biased estimator: the numerator sums ``n - lag`` cross-products
    while the denominator uses all ``n``, so a perfectly periodic series peaks
    at ``(n - lag) / n`` rather than exactly 1.

    Returns None for a constant series. The zero-variance test is *relative*
    (``std <= 1e-9 * scale``): summing a hundred copies of 0.01 leaves ~7e-18 of
    floating-point residue, and an absolute ``> 0`` check would happily divide
    that noise by itself and report a strong correlation that does not exist.
    """
    n = len(series)
    if lag < 1 or n <= lag:
        return None
    mu = sum(series) / n
    denominator = sum((x - mu) ** 2 for x in series)
    scale = max(abs(x) for x in series)
    if scale <= 0 or denominator / n <= (RELATIVE_ZERO_TOLERANCE * scale) ** 2:
        return None
    numerator = sum((series[t] - mu) * (series[t - lag] - mu) for t in range(lag, n))
    return numerator / denominator


def abs_return_acf(returns: list[float], lags: tuple[int, ...] = DEFAULT_ACF_LAGS) -> dict[int, float | None]:
    """ACF of |r| — the standard volatility-clustering signature."""
    absolute = [abs(r) for r in returns]
    return {lag: acf(absolute, lag) for lag in lags}


def volatility_clustering_score(
    returns: list[float], max_lag: int = VOL_CLUSTERING_MAX_LAG
) -> float | None:
    """Mean |r| autocorrelation over lags 1..max_lag — one scalar summary.

    Positive and slowly decaying is the real-market signature; a series without
    volatility clustering scores ≈ 0.
    """
    absolute = [abs(r) for r in returns]
    values = [acf(absolute, lag) for lag in range(1, max_lag + 1)]
    available = [v for v in values if v is not None]
    if not available:
        return None
    return sum(available) / len(available)


def hill_tail_index(returns: list[float], side: str = "right") -> float | None:
    """Hill estimator of the tail index α — smaller α means fatter tails.

    Uses the ``k`` largest magnitudes of one tail:
    ``α̂ = k / Σ_{i<k} ln(x_(i) / x_(k))`` with ``k = max(5, floor(0.05·n))``.
    Returns None when that tail holds fewer than ``MIN_OBS_TAIL`` observations —
    a tail estimate from a handful of points is noise, not information.
    """
    if side not in ("right", "left"):
        raise ValueError(f"side must be 'right' or 'left', got {side!r}")

    if side == "right":
        magnitudes = [r for r in returns if r > 0]
    else:
        magnitudes = [-r for r in returns if r < 0]

    n = len(magnitudes)
    if n < MIN_OBS_TAIL:
        return None

    magnitudes.sort(reverse=True)
    k = max(HILL_MIN_K, int(n * HILL_TAIL_FRACTION))
    if k >= n or magnitudes[k] <= 0:
        return None

    # A discrete or degenerate series can have its whole top-k tied, which drives
    # the log-spread to ~0 and the estimate to ~1e15. That is a missing tail, not
    # an infinitely thin one.
    if magnitudes[0] / magnitudes[k] < 1.0 + RELATIVE_ZERO_TOLERANCE:
        return None

    total = sum(math.log(magnitudes[i] / magnitudes[k]) for i in range(k))
    if total <= 0:
        return None
    return k / total


# ── Herding (Kamyab ABM) ─────────────────────────────────────────────────────

def herding_intensity(demand: float, supply: float, total: float) -> float | None:
    """|D - S| / N — how one-sided the crowd is, regardless of direction.

    ``demand``/``supply`` may be agent counts or capital-weighted pressures;
    ``total`` is the matching population size or total weight.
    """
    if total <= 0:
        return None
    return abs(demand - supply) / total


def herding_direction(demand: float, supply: float, total: float) -> float | None:
    """(D - S) / N in [-1, 1] — which way the crowd leans."""
    if total <= 0:
        return None
    return (demand - supply) / total


# ── Report ───────────────────────────────────────────────────────────────────

class StylizedFactsReport(BaseModel):
    """Statistical fingerprint of one return series. Every metric is nullable."""

    label: str = ""
    n_observations: int = 0

    mean_return: float | None = None
    std_return: float | None = None
    excess_kurtosis: float | None = None

    acf_return_1: float | None = None      # ≈ 0 for real markets (no linear predictability)
    acf_abs_1: float | None = None
    acf_abs_5: float | None = None
    acf_abs_10: float | None = None
    acf_abs_20: float | None = None
    volatility_clustering_score: float | None = None

    hill_right: float | None = None
    hill_left: float | None = None

    skipped_metrics: list[str] = Field(default_factory=list)

    def available_metrics(self) -> dict[str, float]:
        """Metric name → value, for metrics that could actually be computed."""
        return {
            name: value
            for name, value in self.model_dump().items()
            if name in FITNESS_METRIC_NAMES and isinstance(value, (int, float))
        }


def compute_stylized_facts(
    *,
    prices: list[float] | None = None,
    returns: list[float] | None = None,
    label: str = "",
) -> StylizedFactsReport:
    """Build a StylizedFactsReport from either a price series or log returns.

    Exactly one of ``prices`` or ``returns`` must be given.
    """
    if (prices is None) == (returns is None):
        raise ValueError("pass exactly one of prices= or returns=")

    series = log_returns(prices) if prices is not None else list(returns or [])
    abs_acf = abs_return_acf(series)

    report = StylizedFactsReport(
        label=label,
        n_observations=len(series),
        mean_return=mean_return(series),
        std_return=std_return(series),
        excess_kurtosis=excess_kurtosis(series),
        acf_return_1=acf(series, 1),
        acf_abs_1=abs_acf.get(1),
        acf_abs_5=abs_acf.get(5),
        acf_abs_10=abs_acf.get(10),
        acf_abs_20=abs_acf.get(20),
        volatility_clustering_score=volatility_clustering_score(series),
        hill_right=hill_tail_index(series, "right"),
        hill_left=hill_tail_index(series, "left"),
    )
    report.skipped_metrics = [
        name for name in FITNESS_METRIC_NAMES if getattr(report, name) is None
    ]
    return report


# ── Distance / fitness ───────────────────────────────────────────────────────

DEFAULT_FITNESS_WEIGHTS: dict[str, float] = {
    "excess_kurtosis": 0.30,
    "std_return": 0.20,
    "acf_abs_1": 0.20,
    "acf_abs_5": 0.10,
    "acf_abs_10": 0.05,
    "hill_right": 0.075,
    "hill_left": 0.075,
    "acf_return_1": 0.0,   # reported for diagnostics, not optimised against
}

FITNESS_METRIC_NAMES: tuple[str, ...] = (
    "std_return",
    "excess_kurtosis",
    "acf_return_1",
    "acf_abs_1",
    "acf_abs_5",
    "acf_abs_10",
    "acf_abs_20",
    "volatility_clustering_score",
    "hill_right",
    "hill_left",
)

# Lower bounds on the normalisation scale, so a real value near zero cannot
# blow a term up to infinity.
_SCALE_FLOORS: dict[str, float] = {
    "std_return": 1e-3,
    "excess_kurtosis": 0.5,
    "acf_return_1": 0.05,
    "acf_abs_1": 0.02,
    "acf_abs_5": 0.02,
    "acf_abs_10": 0.02,
    "acf_abs_20": 0.02,
    "volatility_clustering_score": 0.02,
    "hill_right": 0.5,
    "hill_left": 0.5,
}
_DEFAULT_SCALE_FLOOR = 1e-3


class MetricContribution(BaseModel):
    """One metric's share of the total distance — the GA dashboard reads these."""

    metric: str
    weight: float
    model_value: float
    real_value: float
    scale: float
    contribution: float


class DistanceResult(BaseModel):
    distance: float
    normalized: bool
    contributions: list[MetricContribution] = Field(default_factory=list)
    skipped_metrics: list[str] = Field(default_factory=list)
    weight_used: float = 0.0


def stylized_facts_distance(
    model: StylizedFactsReport,
    real: StylizedFactsReport,
    weights: dict[str, float] | None = None,
    normalize: bool = True,
) -> DistanceResult:
    """Weighted squared distance between two fingerprints — lower is better.

    ``normalize=True`` (default) divides each difference by the scale of the
    real value:

        distance = Σ wᵢ ((mᵢ_model - mᵢ_real) / sᵢ)²  /  Σ wᵢ

    Scale normalisation matters: on real BTC data ``excess_kurtosis ≈ 7.0`` while
    ``std_return ≈ 0.022``, so the raw Kamyab form ``Σ wᵢ (Δmᵢ)²`` is dominated by
    kurtosis alone and the optimiser ignores volatility clustering entirely. Pass
    ``normalize=False`` for the literal published formula.

    Dividing by the *used* weight sum keeps runs comparable when some metrics are
    unavailable — otherwise a short series would score artificially well simply
    by having fewer terms.
    """
    active = weights if weights is not None else DEFAULT_FITNESS_WEIGHTS

    contributions: list[MetricContribution] = []
    skipped: list[str] = []
    total = 0.0
    weight_used = 0.0

    for metric, weight in active.items():
        if weight <= 0:
            continue
        model_value = getattr(model, metric, None)
        real_value = getattr(real, metric, None)
        if model_value is None or real_value is None:
            skipped.append(metric)
            continue

        if normalize:
            floor = _SCALE_FLOORS.get(metric, _DEFAULT_SCALE_FLOOR)
            scale = max(abs(real_value), floor)
        else:
            scale = 1.0

        term = weight * (((model_value - real_value) / scale) ** 2)
        total += term
        weight_used += weight
        contributions.append(
            MetricContribution(
                metric=metric,
                weight=weight,
                model_value=model_value,
                real_value=real_value,
                scale=scale,
                contribution=term,
            )
        )

    distance = total / weight_used if weight_used > 0 else 0.0
    contributions.sort(key=lambda c: c.contribution, reverse=True)
    return DistanceResult(
        distance=distance,
        normalized=normalize,
        contributions=contributions,
        skipped_metrics=skipped,
        weight_used=weight_used,
    )
