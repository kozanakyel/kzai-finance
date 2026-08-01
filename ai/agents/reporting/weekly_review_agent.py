"""Agent producing the weekly review's prose sections (plan 013)."""
from __future__ import annotations

import json

from ai.config.ai_settings import AI_SETTINGS
from ai.prompts.reporting.weekly_review_prompt import build_weekly_review_prompt
from ai.schemas.reporting.weekly_review import WeeklyReview
from ai.services.reporting.weekly_review_service import WeeklyReviewService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.reporting.weekly_review")


class WeeklyReviewAgent:
    """One LLM call: weekly facts dict → English review. Never raises.

    The fallback is a deterministic template over the same facts, flagged
    ``fallback=True`` — a bad LLM week still produces a complete, honest
    review whose numbers all come from the digest.
    """

    def __init__(self, service: WeeklyReviewService | None = None) -> None:
        self._service = service or WeeklyReviewService(
            AI_SETTINGS.WEEKLY_REVIEW_CONFIG
        )

    async def run(self, facts: dict) -> WeeklyReview:
        prompt = build_weekly_review_prompt(json.dumps(facts, ensure_ascii=False))
        try:
            return await self._service.execute(prompt)
        except Exception as exc:
            logger.warning(
                "weekly_review failed: %r — returning template fallback", exc
            )
            return _template_review(facts)


def _fmt(value: object, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}{suffix}"
    return f"{value}{suffix}"


def _template_review(facts: dict) -> WeeklyReview:
    """Deterministic English prose from the facts — no LLM, no invented numbers."""
    symbol = facts.get("symbol", "?")
    week_move = facts.get("week_move") or {}
    scoring = (facts.get("week_scoring") or {}).get("short") or {}
    days = facts.get("days") or []

    hits = [d for d in days if d.get("short_hit") is True]
    misses = [d for d in days if d.get("short_hit") is False]
    miss_dates = ", ".join(d.get("date", "?") for d in misses) or "none"

    headline = (
        f"{symbol} week {facts.get('week_start', '?')} to {facts.get('week_end', '?')}: "
        f"{len(hits)} hit(s), {len(misses)} miss(es); realized week move "
        f"{_fmt(week_move.get('pct'), '%')} ({week_move.get('realized') or 'pending'})."
    )
    week_reviewed = (
        f"Short-term hit rate this week: {_fmt(scoring.get('hit_rate'))} on "
        f"{scoring.get('n_evaluated', 0)} evaluated day(s), "
        f"{scoring.get('n_pending', 0)} pending. Missed day(s): {miss_dates}. "
        f"{facts.get('n_days_without_run', 0)} calendar day(s) had no stored run."
    )

    outlook = facts.get("latest_outlook") or {}
    mm = outlook.get("market_maker") or {}
    gt = outlook.get("game_theory") or {}
    behavioral_story = (
        f"Latest stored positioning read: crowded side {mm.get('crowded_side') or 'n/a'}; "
        f"liquidity-hunt zone {mm.get('liquidity_hunt_zone') or 'n/a'}; "
        f"game-theory trap type {gt.get('trap_type') or 'n/a'} at probability "
        f"{_fmt(gt.get('trap_probability'))}."
    )
    scenario_bits = [
        f"{s.get('type', '?')} ({_fmt(s.get('probability'))})"
        for s in (outlook.get("scenarios") or [])[:4]
    ]
    next_week_outlook = (
        "Stored scenario weights for the coming week: "
        + (", ".join(scenario_bits) if scenario_bits else "not available")
        + f". Invalidation: {outlook.get('invalidation_condition') or 'n/a'}."
    )

    cumulative = facts.get("cumulative") or {}
    risk_bits = [
        "Automatically generated summary (review service unavailable); figures are quoted directly from the weekly digest.",
        "Simulated research output — not financial advice.",
    ]
    if not cumulative.get("statistically_credible", False):
        risk_bits.append(
            "The cumulative sample is below the 30-day credibility floor — weekly numbers describe the week, they do not claim skill."
        )

    return WeeklyReview(
        headline=headline,
        week_reviewed=week_reviewed,
        behavioral_story=behavioral_story,
        next_week_outlook=next_week_outlook,
        watch_items=[
            "Medium-term (7-day) calls made this week resolve in next week's digest.",
            "Verify the stored invalidation conditions before relying on any verdict.",
        ],
        risk_note=" ".join(risk_bits),
        language="en",
        fallback=True,
    )
