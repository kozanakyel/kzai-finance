"""Scores the ledgered crowd against what the market did. Pure, free.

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

from app.crowd.config import POPULATIONS_WITHOUT_ORDER_SOURCE
from app.crowd.models import CrowdRunRecord
from app.evaluation.exposure import ExposureMatch, exposure_matches
from app.evaluation.track_record import (
    BIAS_TO_DIRECTION,
    DIRECTION_THRESHOLD_PCT,
    band_direction,
)
from app.finance.flows import split_flows
from app.finance.models import FlowSplit
from app.market.models import DailyPrice
from app.people.models import Persona, PersonaDayRecord


class CohortPnL(BaseModel):
    """P&L is net of deposits: new cash is not a gain. ``subtype`` is set
    on the sub-type rows; the archetype rows leave it None."""

    archetype: str
    subtype: str | None = None
    n_personas: int
    start_equity_usd: float
    end_equity_usd: float
    deposits_usd: float = 0.0
    pnl_usd: float
    pnl_pct: float | None
    n_buys: int
    n_sells: int
    n_holds: int
    n_fallback: int
    n_reflex_orders: int = 0
    n_asleep: int = 0                          # Rows with no call because nobody looked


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
    subtype_cohorts: list[CohortPnL] = Field(default_factory=list)   # empty without personas
    n_asleep: int = 0
    crowd_start_equity_usd: float = 0.0
    crowd_end_equity_usd: float = 0.0
    crowd_deposits_usd: float = 0.0          # P&L below is net of it
    buy_and_hold_pct: float | None = None
    crowd_pnl_pct: float | None = None
    # Against a passive wallet with the crowd's average share of the coin; hindsight, see exposure.py.
    exposure: list[ExposureMatch] = Field(default_factory=list)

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

    # What each day's own decisions alone would read by the same rule, beside the stored
    # verdict and never instead of it. Empty where the rows do not say who placed an order.
    own_verdicts: dict[date, str] = Field(default_factory=dict)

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


def run_flow_split(run: CrowdRunRecord, days: list[PersonaDayRecord]) -> FlowSplit | None:
    """The run's flow split into own decisions and automatic orders, from its stored rows.

    Recomputed on every read and stored nowhere: the run, its verdict and its seal stay as
    they are. None when there are no rows or they do not carry the order's origin."""
    if not days or run.population_id in POPULATIONS_WITHOUT_ORDER_SOURCE:
        return None
    return split_flows(
        ((d.decision.order_source, d.decision.trigger, d.order) for d in days),
        run.crowd_equity_usd, run.verdict_margin,
    )


def _own_verdicts(scored: list[CrowdRunRecord], days: list[PersonaDayRecord]) -> dict[date, str]:
    by_run: dict[object, list[PersonaDayRecord]] = defaultdict(list)
    for d in days:
        by_run[d.run_id].append(d)
    splits = ((r.simulation_date, run_flow_split(r, by_run[r.run_id])) for r in scored)
    return {day: split.own_verdict for day, split in splits if split is not None}


def _cohort_pnl(by_persona: dict[str, list[PersonaDayRecord]], key_of, subtype_of=None) -> list[CohortPnL]:
    """One row per cohort key: start equity before the first deposit, end equity at the last
    scored close, deposits counted separately so P&L is net of them."""
    start: dict[str, float] = defaultdict(float)
    end: dict[str, float] = defaultdict(float)
    n: Counter = Counter()
    actions: dict[str, Counter] = defaultdict(Counter)
    fallback: Counter = Counter()
    deposits: dict[str, float] = defaultdict(float)
    reflex: Counter = Counter()
    asleep: Counter = Counter()
    arch_of: dict[str, str] = {}
    for code, rows in by_persona.items():
        key = key_of(code, rows)
        if key is None:
            continue
        arch_of[key] = rows[0].archetype
        n[key] += 1
        # Start equity before the first day's deposit: state_before already carries it,
        # so take it back out and count every deposit in the window separately.
        start[key] += rows[0].state_before.equity_usd - rows[0].deposit_usd
        # End equity marked at the last scored day's close (state_after is at that close).
        end[key] += rows[-1].state_after.equity_usd
        for r in rows:
            actions[key][r.order.side.value] += 1
            deposits[key] += r.deposit_usd
            if r.decision.is_fallback:
                fallback[key] += 1
            if r.decision.order_source in ("reflex", "schedule") and r.order.side.value != "HOLD":
                reflex[key] += 1
            if r.decision.asleep:
                asleep[key] += 1
    out = []
    for key in sorted(n):
        s, e, dep = start[key], end[key], deposits[key]
        out.append(
            CohortPnL(
                archetype=arch_of[key], subtype=subtype_of(key) if subtype_of else None, n_personas=n[key],
                start_equity_usd=round(s, 2), end_equity_usd=round(e, 2), deposits_usd=round(dep, 2),
                pnl_usd=round(e - s - dep, 2), pnl_pct=round((e - s - dep) / s * 100, 3) if s else None,
                n_buys=actions[key]["BUY"], n_sells=actions[key]["SELL"],
                n_holds=actions[key]["HOLD"], n_fallback=fallback[key],
                n_reflex_orders=reflex[key], n_asleep=asleep[key],
            )
        )
    return out


def evaluate_crowd(
    runs: list[CrowdRunRecord],
    persona_days: list[PersonaDayRecord],
    prices: list[DailyPrice],
    threshold_pct: float = DIRECTION_THRESHOLD_PCT,
    personas: list[Persona] | None = None,
) -> CrowdTrackRecord:
    """``personas`` adds the sub-type cohort table; without it the
    archetype table alone is scored, as before."""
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
    for rows in by_persona.values():
        rows.sort(key=lambda r: r.simulation_date)
    cohorts = _cohort_pnl(by_persona, lambda code, rows: rows[0].archetype)
    subtype_by_code = {p.persona_code: p.subtype for p in (personas or []) if p.subtype}
    subtype_cohorts = _cohort_pnl(
        by_persona, lambda code, rows: f"{rows[0].archetype}/{subtype_by_code[code]}" if code in subtype_by_code else None,
        subtype_of=lambda key: key.split("/", 1)[1],
    )
    crowd_start = sum(c.start_equity_usd for c in cohorts)
    crowd_end = sum(c.end_equity_usd for c in cohorts)
    crowd_deposits = sum(c.deposits_usd for c in cohorts)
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
        cohorts=cohorts, subtype_cohorts=subtype_cohorts,
        n_asleep=sum(1 for d in days if d.decision.asleep),
        crowd_start_equity_usd=round(crowd_start, 2), crowd_end_equity_usd=round(crowd_end, 2),
        crowd_deposits_usd=round(crowd_deposits, 2),
        buy_and_hold_pct=round(bah, 3) if bah is not None else None,
        crowd_pnl_pct=(
            round((crowd_end - crowd_start - crowd_deposits) / crowd_start * 100, 3) if crowd_start else None
        ),
        exposure=exposure_matches(scored, days),
        mm_start_equity_usd=mm_start, mm_end_equity_usd=round(mm_end, 2),
        mm_pnl_usd=round(mm_end - mm_start, 2), mm_fee_income_usd=round(mm_fees, 2),
        corr_activity_absret=_corr(activity, absret),
        corr_flow_nextret=_corr(flow, nextret),
        corr_implied_real=_corr(implied, real),
        n_corr=len(activity),
        verdict_hit_rate=round(hits / n_v, 4) if n_v else None,
        verdict_n=n_v, verdict_spread=dict(spread),
        neutral_baseline=round(neutral_days / n_v, 4) if n_v else None,
        own_verdicts=_own_verdicts(scored, days),
        models=models,
        total_cost_usd=round(sum(r.cost_usd for r in runs), 4),
    )
