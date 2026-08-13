"""Weekly review chain (plan 013).

Weekly digest + the week's stored MM/GT calls + the latest outlook material →
one ``WeeklyReviewAgent`` call → prose sections for the weekly report.

Everything numeric comes from the digest (which reuses ``evaluate_track_record``)
or is quoted verbatim from persisted payloads — the LLM only writes prose around
figures it was handed. Cost: $0 base + exactly one narrative call.
"""
from __future__ import annotations

from datetime import date, timedelta

from ai.schemas.reporting.weekly_review import WeeklyReview
from core.domain.evaluation import TrackRecordReport, WeeklyDigest
from core.domain.repositories import IDataStore
from core.domain.simulation_record import SimulationRunRecord
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.weekly_report")


def _r(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(float(value), digits)


def _week_runs_by_day(
    simulations: list[SimulationRunRecord],
    digest: WeeklyDigest,
) -> dict[date, SimulationRunRecord]:
    """Latest run per day inside the digest window, same engine as the digest."""
    by_day: dict[date, SimulationRunRecord] = {}
    for run in simulations:
        if not (digest.week_start <= run.simulation_date <= digest.week_end):
            continue
        if run.engine_version != digest.engine_version:
            continue
        held = by_day.get(run.simulation_date)
        if held is None or run.generated_at > held.generated_at:
            by_day[run.simulation_date] = run
    return by_day


def _scoring_summary(report: TrackRecordReport | None) -> dict:
    if report is None:
        return {"hit_rate": None, "n_evaluated": 0, "n_pending": 0, "baselines": None}
    return {
        "hit_rate": _r(report.hit_rate),
        "n_evaluated": report.n_evaluated,
        "n_pending": report.n_skipped_no_realized_price,
        "baselines": {
            "xgboost": _r(report.baselines.xgboost),
            "xgboost_n": report.baselines.xgboost_n,
            "always_up": _r(report.baselines.always_up),
            "persistence": _r(report.baselines.persistence),
        },
    }


def weekly_review_facts(
    digest: WeeklyDigest,
    simulations: list[SimulationRunRecord],
    cumulative: TrackRecordReport | None = None,
    sentiment_explanation: str | None = None,
) -> dict:
    """Every number the weekly review may mention, pre-computed. Pure — no I/O."""
    runs_by_day = _week_runs_by_day(simulations, digest)
    missing: list[str] = []

    days: list[dict] = []
    for row in digest.days:
        run = runs_by_day.get(row.simulation_date)
        payload = (run.payload or {}) if run is not None else {}
        mm = payload.get("market_maker") or {}
        gt = payload.get("game_theory") or {}
        days.append(
            {
                "date": row.simulation_date.isoformat(),
                "short_bias": row.short_bias,
                "medium_bias": row.medium_bias,
                "confidence": _r(row.confidence, 2),
                "next_day_pct": _r(row.next_day_pct, 2),
                "next_day_realized": row.next_day_realized,
                "short_hit": row.short_hit,
                "trap_type": gt.get("trap_type"),
                "trap_probability": _r(gt.get("trap_probability"), 2),
                "crowded_side": mm.get("crowded_side"),
                "liquidity_hunt_zone": mm.get("liquidity_hunt_zone"),
            }
        )

    # Next week's material: the newest run in the window that has a full payload
    # (numeric-forecast rows carry no scenarios/MM/GT).
    latest_outlook = None
    for day in sorted(runs_by_day, reverse=True):
        payload = runs_by_day[day].payload or {}
        scenario_set = payload.get("scenarios") or {}
        mm = payload.get("market_maker") or {}
        gt = payload.get("game_theory") or {}
        if not (scenario_set or mm or gt):
            continue
        latest_outlook = {
            "scenarios": [
                {
                    "type": s.get("scenario_type", ""),
                    "probability": _r(s.get("probability"), 2),
                    "price_target_pct": _r(s.get("price_target_pct"), 2),
                    "key_catalyst": s.get("key_catalyst", ""),
                    "invalidation_condition": s.get("invalidation_condition", ""),
                }
                for s in (scenario_set.get("scenarios") or [])[:4]
            ],
            "market_maker": {
                "crowded_side": mm.get("crowded_side", "unknown"),
                "liquidity_hunt_zone": mm.get("liquidity_hunt_zone", ""),
                "preferred_strategy": mm.get("preferred_strategy", ""),
            },
            "game_theory": {
                "trap_type": gt.get("trap_type", "none"),
                "trap_probability": _r(gt.get("trap_probability"), 2),
                "dominant_group": gt.get("dominant_group", ""),
                "strategic_interpretation": gt.get("strategic_interpretation", ""),
            },
            "invalidation_condition": payload.get("invalidation_condition", ""),
            "risk_warning": payload.get("risk_warning", ""),
        }
        break
    if latest_outlook is None:
        missing.append("outlook_payload")
    if sentiment_explanation is None:
        missing.append("sentiment")

    return {
        "symbol": digest.symbol,
        "week_start": digest.week_start.isoformat(),
        "week_end": digest.week_end.isoformat(),
        "engine_version": digest.engine_version or "unknown",
        "week_move": {"pct": _r(digest.week_pct, 2), "realized": digest.week_realized},
        # Calendar days with no stored run (cron gaps) — NOT prediction misses.
        "n_days_without_run": digest.n_missed_days,
        "days": days,
        "week_scoring": {
            "short": _scoring_summary(digest.short_report),
            "medium": {
                k: v
                for k, v in _scoring_summary(digest.medium_report).items()
                if k != "baselines"
            },
        },
        "cumulative": {
            "hit_rate": _r(cumulative.hit_rate) if cumulative else None,
            "n_evaluated": cumulative.n_evaluated if cumulative else 0,
            "statistically_credible": (
                cumulative.is_statistically_credible if cumulative else False
            ),
        },
        "latest_outlook": latest_outlook,
        "sentiment_explanation": sentiment_explanation,
        "missing": missing,
    }


def render_weekly_markdown(
    digest: WeeklyDigest,
    review: WeeklyReview | None = None,
    facts: dict | None = None,
) -> str:
    """The weekly report as Markdown — shared by the CLI and the app page.

    **The behavioral simulation is the product and leads the report** — the
    personalities' crowd read, the market-maker incentive view and the game
    theorist's trap calls. The scoreboard (day table + reference models) is the
    accountability appendix, not the headline: XGBoost / always-UP / persistence
    are measuring sticks the simulation must beat, never the product itself.

    Pure formatting: every number comes from the digest or verbatim from stored
    payloads (via ``facts`` = ``weekly_review_facts()`` output, $0 to compute);
    the optional review contributes prose only.
    """
    from core.domain.evaluation import MIN_CREDIBLE_SAMPLE

    lines: list[str] = []
    lines.append(f"# Weekly Behavioral Review — {digest.symbol}")
    lines.append("")
    lines.append(f"**Week:** {digest.week_start} → {digest.week_end}  ")
    lines.append(f"**Engine:** `{digest.engine_version or 'n/a'}`  ")
    week_move = (
        f"{digest.week_pct:+.2f}% ({digest.week_realized})"
        if digest.week_pct is not None
        else "pending (missing a close)"
    )
    lines.append(f"**Realized week move:** {week_move}  ")
    if digest.n_missed_days:
        lines.append(
            f"**Missed days:** {digest.n_missed_days} of 7 — no stored run "
            f"(no-backfill policy: these days are gone, not late)  "
        )
    lines.append("")

    if review is not None:
        if review.fallback:
            lines.append(
                "*Narrative service unavailable — deterministic template prose; "
                "all figures come from the digest.*"
            )
            lines.append("")
        lines.append(f"**{review.headline}**")
        lines.append("")

    # ── 1. The behavioral week — the product leads ───────────────────────────
    if review is not None:
        lines.append("## The behavioral story")
        lines.append(review.behavioral_story)
        lines.append("")

    fact_days = (facts or {}).get("days") or []
    if any(d.get("trap_type") or d.get("crowded_side") for d in fact_days):
        lines.append("## The week's behavioral calls — market maker & game theorist")
        lines.append("| Date | Trap call | Prob. | Crowded side | Liquidity-hunt zone |")
        lines.append("| :-- | :-- | --: | :-- | :-- |")
        for d in fact_days:
            prob = d.get("trap_probability")
            lines.append(
                f"| {d.get('date', '?')} | {d.get('trap_type') or 'n/a'} "
                f"| {'n/a' if prob is None else f'{prob:.0%}'} "
                f"| {d.get('crowded_side') or 'n/a'} "
                f"| {d.get('liquidity_hunt_zone') or 'n/a'} |"
            )
        lines.append("")

    if review is not None:
        lines.append("## Next week — scenarios and positioning")
        lines.append(review.next_week_outlook)
        lines.append("")
        lines.append("## The week reviewed")
        lines.append(review.week_reviewed)
        lines.append("")
        if review.watch_items:
            lines.append("**Watch items:**")
            for item in review.watch_items:
                lines.append(f"- {item}")
            lines.append("")

    # ── 2. Accountability — the scoreboard the product answers to ────────────
    lines.append("## Accountability — scored against reference models")
    lines.append(
        "*The references are measuring sticks, not products: XGBoost is our own "
        "internal ML model, always-UP and persistence are naive rules. The "
        "simulation's claim to exist is beating them over a credible sample.*"
    )
    lines.append("")
    lines.append("| Date | Short bias | Medium bias | Conf | Next-day move | Hit |")
    lines.append("| :-- | :-- | :-- | --: | --: | :-: |")
    for row in digest.days:
        hit = "-" if row.short_hit is None else ("OK" if row.short_hit else "X")
        move = (
            f"{row.next_day_pct:+.2f}% ({row.next_day_realized})"
            if row.next_day_pct is not None
            else "pending"
        )
        lines.append(
            f"| {row.simulation_date} | {row.short_bias} | {row.medium_bias} "
            f"| {row.confidence:.0%} | {move} | {hit} |"
        )
    lines.append("")

    for label, rep in (
        ("Short-term (1-day horizon)", digest.short_report),
        ("Medium-term (7-day horizon)", digest.medium_report),
    ):
        lines.append(f"### {label} — this week")
        if rep is None or rep.n_evaluated == 0:
            pending = rep.n_skipped_no_realized_price if rep else 0
            lines.append(
                f"Nothing scoreable yet ({pending} verdict(s) pending a realized close)."
            )
        else:
            lines.append(
                f"Hit rate **{rep.hit_rate:.0%}** on {rep.n_evaluated} day(s) — "
                f"references on the same days: XGBoost (internal ML) "
                f"{'n/a' if rep.baselines.xgboost is None else f'{rep.baselines.xgboost:.0%}'}"
                f" ({rep.baselines.xgboost_n} day(s)), "
                f"always-UP "
                f"{'n/a' if rep.baselines.always_up is None else f'{rep.baselines.always_up:.0%}'}, "
                f"persistence "
                f"{'n/a' if rep.baselines.persistence is None else f'{rep.baselines.persistence:.0%}'}"
                f" ({rep.baselines.persistence_n} day(s)). "
                f"{rep.n_skipped_no_realized_price} pending."
            )
            lines.append("")
            lines.append(
                f"CAVEAT: one week is {rep.n_evaluated} day(s) — far below the "
                f"{MIN_CREDIBLE_SAMPLE}-day minimum. Weekly numbers describe the week; "
                f"only the cumulative record (below) can claim skill."
            )
        lines.append("")

    if review is not None:
        lines.append(f"*{review.risk_note}*")
        lines.append("")

    lines.append("## Cumulative record — run `evaluate` for the full tables")
    lines.append("```")
    lines.append(f"venv/Scripts/python.exe main.py evaluate --symbol {digest.symbol}")
    lines.append(f"venv/Scripts/python.exe main.py evaluate --symbol {digest.symbol} --bias medium")
    lines.append("```")
    lines.append("")
    calls_note = (
        "One narrative LLM call; every figure comes from the digest."
        if review is not None and not review.fallback
        else "Zero LLM calls."
    )
    lines.append(f"*{calls_note} For informational purposes only. Not financial advice.*")
    return "\n".join(lines)


async def generate_weekly_review(
    store: IDataStore,
    digest: WeeklyDigest,
    simulations: list[SimulationRunRecord],
    cumulative: TrackRecordReport | None = None,
    review_agent=None,
) -> tuple[dict, WeeklyReview]:
    """Facts + one narrative call. The only paid path of the weekly report."""
    # Heavy/agent imports stay local so importing the chain costs nothing.
    from ai.agents.reporting.weekly_review_agent import WeeklyReviewAgent

    sentiment_explanation: str | None = None
    try:
        sentiments = await store.fetch_sentiments(
            digest.symbol, digest.week_start - timedelta(days=7), digest.week_end
        )
        if sentiments:
            sentiment_explanation = (
                sorted(sentiments, key=lambda s: s.date)[-1].explanation or None
            )
    except Exception as exc:  # a missing sentiment must not sink the review
        logger.warning("weekly_review sentiment fetch failed: %r", exc)

    facts = weekly_review_facts(
        digest, simulations, cumulative=cumulative,
        sentiment_explanation=sentiment_explanation,
    )
    agent = review_agent or WeeklyReviewAgent()
    review = await agent.run(facts)
    logger.info(
        "weekly_review_done symbol=%s week=%s..%s fallback=%s",
        digest.symbol, digest.week_start, digest.week_end, review.fallback,
    )
    return facts, review
