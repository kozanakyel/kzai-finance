"""The agency table (plan 019 stage 3) — free tier, pure counting over rows."""
from __future__ import annotations

from datetime import date
from uuid import uuid4

import pytest

from ai.evaluation.agency import (
    ablation_change_share,
    archetype_ordering,
    build_report,
    card_swap_follow_share,
    grounding_share,
    person_icc,
    rule_reproducibility,
)
from ai.evaluation.agency import test_retest as retest_share  # not a test: pytest must not collect it
from core.domain.crowd import (
    CrowdRunAudit,
    OrderSide,
    PersonaDayRecord,
    PersonaDecision,
    PersonaOrder,
    PersonaRuleAudit,
    PersonaState,
)
from core.domain.entities import DailyPrice

pytestmark = pytest.mark.free
D1, D2, D3 = date(2026, 10, 1), date(2026, 10, 2), date(2026, 10, 3)
RUN = uuid4()


def _row(code, arch, side, day=D1, trigger="judgement", grounded=True, source="decision", version="019"):
    st = PersonaState(cash_usd=100.0, btc_units=0.0, equity_usd=100.0)
    return PersonaDayRecord(
        run_id=RUN, population_id="p", persona_code=code, symbol="BTCUSDT", simulation_date=day, archetype=arch, model="m",
        state_before=st, decision=PersonaDecision(trigger=trigger, action=side, grounding_ok=grounded, order_source=source,
                                                   prompt_version=version, read="bullish"),
        order=PersonaOrder(side=side, price=1.0), state_after=st,
    )


B, S, H = OrderSide.BUY, OrderSide.SELL, OrderSide.HOLD


def test_rule_reproducibility_counts_only_evaluated_judgement_rows() -> None:
    audit = CrowdRunAudit(run_id=RUN, population_id="p", symbol="BTCUSDT", simulation_date=D1, rule_version="018", items=[
        PersonaRuleAudit(persona_code="A", archetype="x", llm_trigger="judgement", match=True),
        PersonaRuleAudit(persona_code="B", archetype="x", llm_trigger="judgement", match=False),
        PersonaRuleAudit(persona_code="C", archetype="x", llm_trigger="judgement", match=None),
        PersonaRuleAudit(persona_code="D", archetype="x", llm_trigger="momentum_chase", match=True),
    ])
    assert rule_reproducibility([audit]) == (0.5, 2)
    assert rule_reproducibility([]) == (None, 0)


def test_test_retest_needs_two_samples_and_scores_people_present_in_all() -> None:
    s1 = [_row("A", "x", B), _row("B", "x", H), _row("C", "x", S)]
    s2 = [_row("A", "x", B), _row("B", "x", S), _row("C", "x", S)]
    s3 = [_row("A", "x", B), _row("B", "x", H)]
    assert retest_share([s1]) == (None, 0)
    assert retest_share([s1, s2]) == (pytest.approx(2 / 3, abs=1e-4), 3)
    assert retest_share([s1, s2, s3]) == (0.5, 2), "C is missing from the third sample"


def test_icc_is_high_when_people_differ_and_repeat_themselves() -> None:
    consistent = [_row("A", "x", B, d) for d in (D1, D2, D3)] + [_row("B", "x", S, d) for d in (D1, D2, D3)] + [_row("C", "x", H, d) for d in (D1, D2, D3)]
    assert person_icc(consistent) == 1.0
    noisy = [_row("A", "x", s, d) for s, d in zip((B, S, H), (D1, D2, D3))] + [_row("B", "x", s, d) for s, d in zip((S, H, B), (D1, D2, D3))]
    icc = person_icc(noisy)
    assert icc is not None and icc < 0.1
    assert person_icc([_row("A", "x", B)]) is None, "one day per person says nothing"
    assert person_icc([_row("A", "x", B, D1), _row("A", "x", B, D2)]) is None, "one person says nothing"


def test_ablation_and_card_swap_shares() -> None:
    base = [_row("A", "x", B), _row("B", "x", S), _row("C", "x", H)]
    no_paper = [_row("A", "x", H), _row("B", "x", S), _row("C", "x", H)]
    assert ablation_change_share(base, no_paper) == (pytest.approx(1 / 3, abs=1e-4), 3)
    swapped = [_row("A", "x", S), _row("B", "x", B), _row("C", "x", H)]
    # (A, B) swapped cards and swapped actions: followed. (C, A): C still holds, A sold: not followed.
    assert card_swap_follow_share(base, swapped, [("A", "B"), ("C", "A")]) == (0.5, 2)
    assert card_swap_follow_share(base, swapped, [("B", "B")]) == (None, 0)


def test_grounding_and_ordering_and_the_report_judges_its_gates() -> None:
    rows = [_row("A", "x", B), _row("B", "x", B, grounded=False), _row("R", "x", S, trigger="stop_loss", source="reflex")]
    assert grounding_share(rows) == (0.5, 2)
    up, red = D1, D2
    prices = [DailyPrice(date=up, open=1, high=1, low=1, close=1, volume=1, price_change_pct=2.0, volatility=1),
              DailyPrice(date=red, open=1, high=1, low=1, close=1, volume=1, price_change_pct=-2.0, volatility=1)]
    runs = [(up, [_row("F1", "fomo_trader", B, up), _row("F2", "fomo_trader", B, up), _row("C1", "cautious_investor", H, up),
                  _row("P1", "panic_seller", H, up), _row("M1", "methodical_investor", H, up)]),
            (red, [_row("F1", "fomo_trader", H, red), _row("C1", "cautious_investor", H, red),
                   _row("P1", "panic_seller", S, red), _row("M1", "methodical_investor", H, red)])]
    ordering = archetype_ordering(runs, prices)
    assert ordering == {"fomo_buys_up_days_more_than_cautious": True, "panic_sells_red_days_more_than_methodical": True}
    report = build_report("p", runs, [], prices, retest_samples={up: [runs[0][1]]}, costs_usd=[0.05, 0.07])
    assert report.test_retest == 1.0 and report.gates["test_retest"] is True
    assert report.gates["rule_reproducibility"] is None and report.gates["archetype_ordering"] is True
    assert report.cost_usd_per_day == 0.06 and report.grounding_share == 1.0
    assert "agency · p · all · 2 days" in report.table() and "pass" in report.table()
    cautious = build_report("p", runs, [], prices, cohort="cautious_investor")
    assert cautious.n_people == 1 and cautious.cohort == "cautious_investor"
