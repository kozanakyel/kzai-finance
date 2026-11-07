"""Checklist audit (plan 019 stage 0): how much of a crowd run a rule table reproduces.

The persona prompts (``ai/crowd/checklist_prompts.py``) give every
archetype an ordered list of numeric triggers. This module writes those triggers as
plain predicates and evaluates them on the exact payload a persona saw. Where the
model's (trigger, action) equals the predicates' answer, the model added nothing a
function could not. On 2026-09-17 → 09-30 that was 611 of 611 decisions
(the persona-agency audit of 2026-10-01; v2 post-mortem under docs/paper/v2/).

Rule versions are frozen. ``"015"`` is the checklist the model was given before
2026-09-30 20:13 UTC; ``"018"`` is the plan 018 FOMO change. When plan 019 replaces
the checklist with judgement, ``"018"`` stays the baseline the agency gate is
measured against — never edit a version, add a new one.

Text conditions ("my_pages contains an ALARMING item", "retail chatter says most
BOUGHT") are the only places the model must read. They are evaluated both ways:
``rule_*`` reads them as false, ``alt_*`` as true, and a model answer equal to either
counts as a match.

Pure: no DB, no LLM, no I/O.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Iterable, Optional
from uuid import UUID

from core.crowd.models import JUDGEMENT_TRIGGER, CrowdRunAudit, OrderSide, PersonaRuleAudit

RULE_VERSIONS: tuple[str, ...] = ("015", "018")
CURRENT_RULE_VERSION = "018"
# Commit 481cb64 (plan 018) changed the FOMO prompt; runs generated before this
# instant (UTC) were given checklist "015".
RULE_018_FROM = datetime(2026, 9, 30, 20, 13)

_JUDGEMENT = "judgement"   # a condition only reading text can settle

# Every trigger name each archetype's prompt may answer with, per version.
# tests/unit_tests/evaluation_tests/test_checklist_audit.py keeps this in sync
# with the prompt text.
_UNCHANGED_SINCE_015: dict[str, tuple[str, ...]] = {
    "methodical_investor": ("thesis_break", "overbought_trim", "oversold_scale_in", "pullback_in_uptrend"),
    "whale_accumulator": ("distribute_into_euphoria", "accumulate_into_panic", "fade_retail", "quiet_accumulation"),
    "cautious_investor": ("drawdown_flinch", "risk_alarm_trim", "calm_macro_add"),
    "speculator": ("stop_out", "take_profit", "breakdown", "breakout"),
    "panic_seller": ("red_day_flinch", "headline_shock", "relief_rebuy"),
}
TRIGGER_NAMES: dict[str, dict[str, tuple[str, ...]]] = {
    "015": {"fomo_trader": ("capitulation", "momentum_chase", "regret_reentry"), **_UNCHANGED_SINCE_015},
    "018": {
        "fomo_trader": ("capitulation", "take_profit", "momentum_chase", "regret_reentry"),
        **_UNCHANGED_SINCE_015,
    },
}


def rule_version_for(generated_at: datetime) -> str:
    """The checklist a run's personas were given, from when the run was generated."""
    return "018" if generated_at >= RULE_018_FROM else "015"


# ── comparisons that treat a missing number as "cannot fire" ────────────────

def _lt(a, b) -> bool:
    return a is not None and b is not None and a < b


def _gt(a, b) -> bool:
    return a is not None and b is not None and a > b


def _ge(a, b) -> bool:
    return a is not None and b is not None and a >= b


def _le(a, b) -> bool:
    return a is not None and b is not None and a <= b


def chatter_flags(retail_chatter: Optional[str]) -> tuple[bool, bool]:
    """``(any cohort mostly bought, any cohort mostly sold)`` from the chatter line
    ``social_for`` writes ("most fomo traders bought yesterday (8 of 9)")."""
    text = (retail_chatter or "").lower()
    if not text:
        return False, False
    parts = [p.strip() for p in text.split(";")]
    bought = any(p.startswith("most ") and " bought yesterday" in p for p in parts)
    sold = any(p.startswith("most ") and " sold yesterday" in p for p in parts)
    return bought, sold


def _or_text(hard: bool, text_can_say: bool):
    if hard:
        return True
    return _JUDGEMENT if text_can_say else False


def _and_text(hard: bool, text_can_say: bool):
    if not hard:
        return False
    return _JUDGEMENT if text_can_say else False


def _triggers(archetype: str, payload: dict, version: str) -> list[tuple[str, OrderSide, object]]:
    """The archetype's triggers in prompt order: ``(name, action, condition)`` where
    the condition is True, False or ``_JUDGEMENT``."""
    m = payload.get("market") or {}
    s = payload.get("sentiment") or {}
    w = payload.get("wallet") or {}
    me = payload.get("me") or {}
    social = payload.get("social") or {}
    pages = payload.get("my_pages")
    has_pages = bool(pages)
    most_bought, most_sold = chatter_flags(social.get("retail_chatter"))

    c24 = m.get("price_change_24h_pct")
    c7 = m.get("price_change_7d_pct")
    rsi = m.get("rsi")
    vol = m.get("volatility")
    held = (w.get("units", w.get("btc_units")) or 0) > 0   # rows before 2026-11 say btc_units
    pnl = w.get("unrealized_pnl_pct")
    regret = bool(w.get("regret_flag"))
    tolerance = me.get("loss_tolerance_pct")
    neg_tol = -tolerance if tolerance is not None else None
    buy, sell = OrderSide.BUY, OrderSide.SELL

    if archetype == "fomo_trader":
        capitulation = held and _lt(pnl, neg_tol) and _lt(c24, -2)
        chatter_arm = most_bought and _gt(c24, 1)
        if version == "015":
            hard = _gt(c24, 3) or _gt(s.get("trader"), 0.4)
            return [
                ("capitulation", sell, capitulation),
                ("momentum_chase", buy, _or_text(hard, chatter_arm)),
                ("regret_reentry", buy, regret and _gt(c24, 1.5)),
            ]
        chase_sentiment = me.get("chase_sentiment", 0.4)
        chase_move = me.get("chase_min_move_pct", 0.0)
        take_profit = me.get("take_profit_pct", 8.0)
        hard = _gt(c24, 3) or (_gt(s.get("trader"), chase_sentiment) and _gt(c24, chase_move))
        return [
            ("capitulation", sell, capitulation),
            ("take_profit", sell, held and _ge(pnl, take_profit) and _le(c24, 0)),
            ("momentum_chase", buy, _or_text(hard, chatter_arm)),
            ("regret_reentry", buy, regret and _gt(c24, 1.5)),
        ]
    if archetype == "methodical_investor":
        return [
            ("thesis_break", sell, _lt(c7, -12) and _lt(s.get("fed"), -0.3)),
            ("overbought_trim", sell, _gt(rsi, 70) and _lt(s.get("fed"), 0)),
            ("oversold_scale_in", buy, _lt(rsi, 35) and _gt(c7, -12)),
            ("pullback_in_uptrend", buy, _lt(c24, 0) and _gt(c7, 0) and _lt(rsi, 70)),
        ]
    if archetype == "whale_accumulator":
        overall = s.get("overall")
        return [
            ("distribute_into_euphoria", sell, _gt(overall, 0.4) and _gt(c7, 8)),
            ("accumulate_into_panic", buy, _lt(overall, -0.3) and _lt(c7, -8)),
            ("fade_retail", sell, _and_text(_gt(c24, 2), most_bought)),
            ("fade_retail", buy, _and_text(_lt(c24, -2), most_sold)),
            ("quiet_accumulation", buy, _lt(c24, -2) and _lt(rsi, 45) and _lt(overall, 0.2)),
        ]
    if archetype == "cautious_investor":
        hard_alarm = _lt(s.get("fed"), -0.3) or _lt(s.get("politics"), -0.3)
        if not _gt(vol, 4):
            alarm = False
        elif hard_alarm:
            alarm = True
        else:   # "a CONCRETE new regulatory or geopolitical alarm" in my_pages
            alarm = _JUDGEMENT if has_pages else False
        return [
            ("drawdown_flinch", sell, held and _lt(pnl, neg_tol)),
            ("risk_alarm_trim", sell, alarm),
            ("calm_macro_add", buy, _gt(s.get("fed"), 0.3) and _gt(s.get("overall"), 0) and _lt(vol, 4)),
        ]
    if archetype == "speculator":
        return [
            ("stop_out", sell, held and _lt(pnl, neg_tol)),
            ("take_profit", sell, held and _gt(pnl, 8)),
            ("breakdown", sell, held and _lt(c24, -3) and _lt(rsi, 50)),
            ("breakout", buy, _gt(c24, 3) and _lt(rsi, 80)),
        ]
    if archetype == "panic_seller":
        return [
            ("red_day_flinch", sell, held and _lt(c24, -2.5)),
            ("headline_shock", sell, _and_text(held and _lt(c24, 0), has_pages)),
            ("relief_rebuy", buy, regret and _gt(c24, 2)),
        ]
    raise ValueError(f"unknown archetype {archetype!r}")


def _resolve(triggers, read_text_as: bool) -> tuple[str, OrderSide]:
    for name, action, condition in triggers:
        value = read_text_as if condition == _JUDGEMENT else condition
        if value:
            return name, action
    return "none", OrderSide.HOLD


def checklist_outcome(
    archetype: str, payload: dict, version: str = CURRENT_RULE_VERSION
) -> tuple[tuple[str, OrderSide], Optional[tuple[str, OrderSide]]]:
    """``(strict, alt)``: the checklist's answer with text conditions read as false,
    and — only when it differs — with them read as true."""
    if version not in RULE_VERSIONS:
        raise ValueError(f"unknown rule version {version!r}")
    triggers = _triggers(archetype, payload, version)
    strict = _resolve(triggers, False)
    loose = _resolve(triggers, True)
    return strict, (loose if loose != strict else None)


def audit_decision(
    persona_code: str,
    archetype: str,
    model: str,
    payload: dict,
    llm_trigger: str,
    llm_action: OrderSide,
    is_fallback: bool,
    can_buy: bool,
    can_sell: bool,
    version: str = CURRENT_RULE_VERSION,
    order_source: str = "decision",
) -> PersonaRuleAudit:
    """``match`` is None when there is no model answer to compare: a fallback, or an
    order a reflex / schedule placed without a call (plan 019 stage 2)."""
    strict, alt = checklist_outcome(archetype, payload, version)
    answered = (llm_trigger or "none", OrderSide(llm_action))
    evaluated = not is_fallback and order_source == "decision"
    if not evaluated:
        match = None
    elif answered[0] == JUDGEMENT_TRIGGER:
        # Plan 019 stage 3: a judgement decision names no trigger, so the rule table is
        # compared on the action alone — the agency metric "rule-reproducibility".
        match = answered[1] == strict[1] or (alt is not None and answered[1] == alt[1])
    else:
        match = answered == strict or answered == alt
    return PersonaRuleAudit(
        persona_code=persona_code,
        archetype=archetype,
        model=model,
        is_fallback=is_fallback,
        order_source=order_source,
        llm_trigger=answered[0],
        llm_action=answered[1],
        rule_trigger=strict[0],
        rule_action=strict[1],
        alt_trigger=alt[0] if alt else None,
        alt_action=alt[1] if alt else None,
        match=match,
        can_buy=can_buy,
        can_sell=can_sell,
    )


def audit_run(
    run_id: UUID,
    population_id: str,
    symbol: str,
    simulation_date: date,
    items: Iterable[PersonaRuleAudit],
    crowd_cash_usd: float,
    crowd_equity_usd: float,
    version: str = CURRENT_RULE_VERSION,
) -> CrowdRunAudit:
    """Roll the per-person audits into one row. Nullable, never invented: no
    evaluated decision means ``match_share`` is None, not 0 or 1."""
    rows = list(items)
    evaluated = [r for r in rows if r.match is not None]
    n_match = sum(1 for r in evaluated if r.match)
    return CrowdRunAudit(
        run_id=run_id,
        population_id=population_id,
        symbol=symbol,
        simulation_date=simulation_date,
        rule_version=version,
        n_people=len(rows),
        n_evaluated=len(evaluated),
        n_match=n_match,
        match_share=round(n_match / len(evaluated), 4) if evaluated else None,
        n_judgement=sum(1 for r in rows if r.alt_trigger is not None),
        n_rule_trades=sum(1 for r in rows if r.rule_action != OrderSide.HOLD),
        n_llm_trades=sum(1 for r in evaluated if r.llm_action != OrderSide.HOLD),
        n_can_buy=sum(1 for r in rows if r.can_buy),
        n_can_sell=sum(1 for r in rows if r.can_sell),
        cash_share=round(crowd_cash_usd / crowd_equity_usd, 4) if crowd_equity_usd > 0 else None,
        items=rows,
    )


__all__ = [
    "CURRENT_RULE_VERSION",
    "RULE_018_FROM",
    "RULE_VERSIONS",
    "TRIGGER_NAMES",
    "audit_decision",
    "audit_run",
    "chatter_flags",
    "checklist_outcome",
    "rule_version_for",
]
