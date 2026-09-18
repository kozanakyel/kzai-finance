"""Scores the ledgered crowd against what the market did (plan 015). Pure, free.

Primary questions, in order:
1. Cohort P&L marked to real closes — which kind of person made money.
2. Market-maker book P&L — did the book profit from the crowd, and from the market.
3. Activity vs realized |return| — does crowd activity track how much the market moved.
4. Crowd-implied move vs real move — sign agreement and correlation.
Secondary: verdict direction at the shared ±1% band, with denominator and spread.

Every rate carries its denominator; every statistic is None when unmeasurable.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta

from pydantic import BaseModel, Field

from ai.evaluation.track_record import BIAS_TO_DIRECTION, DIRECTION_THRESHOLD_PCT, band_direction
from core.domain.crowd import CrowdRunRecord, PersonaDayRecord
from core.domain.entities import DailyPrice


class CohortPnL(BaseModel):
    archetype: str
    n_personas: int
    start_equity_usd: float
    end_equity_usd: float
    pnl_usd: float
    pnl_pct: float | None
    n_buys: int
    n_sells: int
    n_holds: int
    n_fallback: int


class ModelBehaviour(BaseModel):
    model: str
    n_decisions: int
    n_fallback: int
    action_shares: dict[str, float]
    mean_latency_s: float | None
    cost_usd: float


class CrowdTrackRecord(BaseModel):
    population_id: str
    symbol: str
    n_runs: int
    n_days_scored: int
    first_day: date | None
    last_day: date | None
    mode_counts: dict[str, int] = Field(default_factory=dict)

    cohorts: list[CohortPnL] = Field(default_factory=list)
    crowd_start_equity_usd: float = 0.0
    crowd_end_equity_usd: float = 0.0
    buy_and_hold_pct: float | None = None
    crowd_pnl_pct: float | None = None

    mm_start_equity_usd: float = 0.0
    mm_end_equity_usd: float = 0.0
    mm_pnl_usd: float = 0.0
    mm_fee_income_usd: float = 0.0

    corr_activity_absret: float | None = None
    corr_flow_nextret: float | None = None
    corr_implied_real: float | None = None
    n_corr: int = 0

    verdict_hit_rate: float | None = None
    verdict_n: int = 0
    verdict_spread: dict[str, int] = Field(default_factory=dict)
    neutral_baseline: float | None = None

    models: list[ModelBehaviour] = Field(default_factory=list)
    total_cost_usd: float = 0.0


def _corr(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return round(num / den, 4) if den else None


def latest_run_per_day(runs: list[CrowdRunRecord]) -> list[CrowdRunRecord]:
    """Newest run per day, oldest day first — the shared "latest run per day" policy."""
    by_day: dict[date, CrowdRunRecord] = {}
    for r in runs:
        cur = by_day.get(r.simulation_date)
        if cur is None or r.generated_at > cur.generated_at:
            by_day[r.simulation_date] = r
    return sorted(by_day.values(), key=lambda r: r.simulation_date)


def evaluate_crowd(
    runs: list[CrowdRunRecord],
    persona_days: list[PersonaDayRecord],
    prices: list[DailyPrice],
    threshold_pct: float = DIRECTION_THRESHOLD_PCT,
) -> CrowdTrackRecord:
    if not runs:
        return CrowdTrackRecord(population_id="", symbol="", n_runs=0, n_days_scored=0, first_day=None, last_day=None)
    population_id = runs[0].population_id
    symbol = runs[0].symbol
    scored = latest_run_per_day(runs)
    kept_run_ids = {r.run_id for r in scored}
    days = [d for d in persona_days if d.run_id in kept_run_ids]
    close_by_date = {p.date: p.close for p in prices}

    # ── Cohort P&L ──────────────────────────────────────────────────────────
    first_day, last_day = scored[0].simulation_date, scored[-1].simulation_date
    by_persona: dict[str, list[PersonaDayRecord]] = defaultdict(list)
    for d in days:
        by_persona[d.persona_code].append(d)
    cohort_start: dict[str, float] = defaultdict(float)
    cohort_end: dict[str, float] = defaultdict(float)
    cohort_n: Counter = Counter()
    cohort_actions: dict[str, Counter] = defaultdict(Counter)
    cohort_fallback: Counter = Counter()
    for code, rows in by_persona.items():
        rows.sort(key=lambda r: r.simulation_date)
        arch = rows[0].archetype
        cohort_n[arch] += 1
        cohort_start[arch] += rows[0].state_before.equity_usd
        # End equity marked at the last scored day's close (state_after is at that close).
        cohort_end[arch] += rows[-1].state_after.equity_usd
        for r in rows:
            cohort_actions[arch][r.order.side.value] += 1
            if r.decision.is_fallback:
                cohort_fallback[arch] += 1
    cohorts = []
    for arch in sorted(cohort_n):
        s, e = cohort_start[arch], cohort_end[arch]
        cohorts.append(
            CohortPnL(
                archetype=arch, n_personas=cohort_n[arch],
                start_equity_usd=round(s, 2), end_equity_usd=round(e, 2),
                pnl_usd=round(e - s, 2), pnl_pct=round((e - s) / s * 100, 3) if s else None,
                n_buys=cohort_actions[arch]["BUY"], n_sells=cohort_actions[arch]["SELL"],
                n_holds=cohort_actions[arch]["HOLD"], n_fallback=cohort_fallback[arch],
            )
        )
    crowd_start = sum(cohort_start.values())
    crowd_end = sum(cohort_end.values())
    first_close = close_by_date.get(first_day, scored[0].close)
    last_close = close_by_date.get(last_day, scored[-1].close)
    bah = (last_close - first_close) / first_close * 100 if first_close else None

    # ── Market maker ────────────────────────────────────────────────────────
    mm_start = 0.0
    mm_end = scored[-1].market_maker.equity_usd
    mm_fees = scored[-1].market_maker.fee_income_usd

    # ── Correlations against realized moves ────────────────────────────────
    activity, absret, flow, nextret, implied, real = [], [], [], [], [], []
    for r in scored:
        nxt = close_by_date.get(r.simulation_date + timedelta(days=1))
        if nxt is None or not r.close:
            continue
        ret = (nxt - r.close) / r.close * 100
        activity.append(r.activity_ratio); absret.append(abs(ret))
        flow.append(r.flow_ratio); nextret.append(ret)
        if r.crowd_implied_move_pct is not None:
            implied.append(r.crowd_implied_move_pct); real.append(ret)

    # ── Verdict (secondary) ─────────────────────────────────────────────────
    hits = 0
    n_v = 0
    spread: Counter = Counter()
    neutral_days = 0
    for r in scored:
        nxt = close_by_date.get(r.simulation_date + timedelta(days=1))
        if nxt is None or not r.close:
            continue
        realized = band_direction((nxt - r.close) / r.close * 100, threshold_pct)
        predicted = BIAS_TO_DIRECTION.get(r.verdict, "NEUTRAL")
        n_v += 1
        spread[r.verdict] += 1
        hits += predicted == realized
        neutral_days += realized == "NEUTRAL"

    # ── Per model ───────────────────────────────────────────────────────────
    per_model: dict[str, list[PersonaDayRecord]] = defaultdict(list)
    for d in days:
        per_model[d.model].append(d)
    models = []
    for m, rows in sorted(per_model.items()):
        acts = Counter(r.order.side.value for r in rows)
        n = len(rows)
        models.append(
            ModelBehaviour(
                model=m, n_decisions=n, n_fallback=sum(1 for r in rows if r.decision.is_fallback),
                action_shares={k: round(v / n, 3) for k, v in acts.items()},
                mean_latency_s=round(sum(r.latency_s for r in rows) / n, 2) if n else None,
                cost_usd=round(sum(r.cost_usd for r in rows), 4),
            )
        )

    return CrowdTrackRecord(
        population_id=population_id, symbol=symbol,
        n_runs=len(runs), n_days_scored=len(scored),
        first_day=first_day, last_day=last_day,
        mode_counts=dict(Counter(r.mode for r in scored)),
        cohorts=cohorts,
        crowd_start_equity_usd=round(crowd_start, 2), crowd_end_equity_usd=round(crowd_end, 2),
        buy_and_hold_pct=round(bah, 3) if bah is not None else None,
        crowd_pnl_pct=round((crowd_end - crowd_start) / crowd_start * 100, 3) if crowd_start else None,
        mm_start_equity_usd=mm_start, mm_end_equity_usd=round(mm_end, 2),
        mm_pnl_usd=round(mm_end - mm_start, 2), mm_fee_income_usd=round(mm_fees, 2),
        corr_activity_absret=_corr(activity, absret),
        corr_flow_nextret=_corr(flow, nextret),
        corr_implied_real=_corr(implied, real),
        n_corr=len(activity),
        verdict_hit_rate=round(hits / n_v, 4) if n_v else None,
        verdict_n=n_v, verdict_spread=dict(spread),
        neutral_baseline=round(neutral_days / n_v, 4) if n_v else None,
        models=models,
        total_cost_usd=round(sum(r.cost_usd for r in runs), 4),
    )
