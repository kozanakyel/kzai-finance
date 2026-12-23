"""The agency table: does a person decide, or does a rule table?

Pure functions over stored rows — the caller runs the replays and hands them in. Every
statistic is None when the sample cannot support it (rule 13), never a default.

* **rule_reproducibility** — share of judgement decisions the frozen ``018`` checklist
  reproduces on the same input (from ``crowd_run_audits``). Gate: < 70%.
* **test_retest** — same input, several samples: share of people whose action is the
  same across all samples. Gate: >= 80%.
* **person_icc** — ICC(1), between-person over total variance of the action coded
  -1/0/+1, across days. Gate: >= 0.5. People must differ more from each other than
  from themselves.
* **ablation_change_share** — share of people whose action changed when the paper was
  removed (``my_pages = null``). Gate: >= 15%.
* **card_swap_follow_share** — among same-cohort pairs whose base decisions differed,
  the share where a person given the other's card took the other's action. Gate: >= 30%.
* **grounding_share** — judgement rows whose evidence the validator confirmed. Gate: >= 95%.
* **archetype_ordering** — cohort ordering that must hold: FOMO buys up-days more than
  the cautious; panic sells red days more than the methodical. Gate: every pair.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable, Optional

from pydantic import BaseModel, Field

from app.crowd.models import CrowdRunAudit
from app.finance.models import OrderSide
from app.market.models import DailyPrice
from app.people.models import JUDGEMENT_TRIGGER, JUDGEMENT_VERSIONS, PersonaDayRecord

GATES = {
    "rule_reproducibility_max": 0.70,
    "test_retest_min": 0.80,
    "person_icc_min": 0.50,
    "ablation_change_min": 0.15,
    "card_swap_follow_min": 0.30,
    "grounding_min": 0.95,
}

ACTION_CODE = {OrderSide.SELL: -1, OrderSide.HOLD: 0, OrderSide.BUY: 1}


class AgencyReport(BaseModel):
    population_id: str
    cohort: Optional[str] = None            # None = everyone
    n_days: int = 0
    n_people: int = 0
    rule_reproducibility: Optional[float] = None
    n_rule_evaluated: int = 0
    test_retest: Optional[float] = None
    n_retest_people: int = 0
    person_icc: Optional[float] = None
    ablation_change_share: Optional[float] = None
    n_ablation_people: int = 0
    card_swap_follow_share: Optional[float] = None
    n_swap_pairs: int = 0
    grounding_share: Optional[float] = None
    n_grounding_rows: int = 0
    archetype_ordering: dict[str, Optional[bool]] = Field(default_factory=dict)
    cost_usd_per_day: Optional[float] = None
    gates: dict[str, Optional[bool]] = Field(default_factory=dict)

    def judge(self) -> "AgencyReport":
        g = GATES
        self.gates = {
            "rule_reproducibility": None if self.rule_reproducibility is None else self.rule_reproducibility < g["rule_reproducibility_max"],
            "test_retest": None if self.test_retest is None else self.test_retest >= g["test_retest_min"],
            "person_icc": None if self.person_icc is None else self.person_icc >= g["person_icc_min"],
            "paper_ablation": None if self.ablation_change_share is None else self.ablation_change_share >= g["ablation_change_min"],
            "card_swap": None if self.card_swap_follow_share is None else self.card_swap_follow_share >= g["card_swap_follow_min"],
            "grounding": None if self.grounding_share is None else self.grounding_share >= g["grounding_min"],
            "archetype_ordering": None if not self.archetype_ordering or any(v is None for v in self.archetype_ordering.values())
            else all(self.archetype_ordering.values()),
        }
        return self

    def table(self) -> str:
        def f(v, pct=True):
            return "n/a" if v is None else (f"{v:.0%}" if pct else f"{v:.2f}")

        def mark(name):
            v = self.gates.get(name)
            return "n/a" if v is None else ("pass" if v else "FAIL")

        rows = [
            f"agency · {self.population_id} · {self.cohort or 'all'} · {self.n_days} days · {self.n_people} people",
            f"  rule-reproducibility {f(self.rule_reproducibility)} of {self.n_rule_evaluated} (gate < 70%) {mark('rule_reproducibility')}",
            f"  test-retest          {f(self.test_retest)} of {self.n_retest_people} (gate >= 80%) {mark('test_retest')}",
            f"  person ICC           {f(self.person_icc, pct=False)} (gate >= 0.5) {mark('person_icc')}",
            f"  paper ablation       {f(self.ablation_change_share)} of {self.n_ablation_people} changed (gate >= 15%) {mark('paper_ablation')}",
            f"  card swap            {f(self.card_swap_follow_share)} of {self.n_swap_pairs} pairs followed the card (gate >= 30%) {mark('card_swap')}",
            f"  grounding            {f(self.grounding_share)} of {self.n_grounding_rows} (gate >= 95%) {mark('grounding')}",
            f"  archetype ordering   {self.archetype_ordering} {mark('archetype_ordering')}",
            f"  cost per day         {'n/a' if self.cost_usd_per_day is None else f'${self.cost_usd_per_day:.4f}'}",
        ]
        return "\n".join(rows)


def _judged(days: Iterable[PersonaDayRecord], cohort: Optional[str]) -> list[PersonaDayRecord]:
    return [
        d for d in days
        if d.decision.trigger == JUDGEMENT_TRIGGER and d.decision.order_source == "decision"
        and (cohort is None or d.archetype == cohort)
    ]


def rule_reproducibility(audits: Iterable[CrowdRunAudit], cohort: Optional[str] = None) -> tuple[Optional[float], int]:
    items = [
        i for a in audits for i in a.items
        if i.llm_trigger == JUDGEMENT_TRIGGER and i.match is not None and (cohort is None or i.archetype == cohort)
    ]
    if not items:
        return None, 0
    return round(sum(1 for i in items if i.match) / len(items), 4), len(items)


def test_retest(samples: list[list[PersonaDayRecord]], cohort: Optional[str] = None) -> tuple[Optional[float], int]:
    """``samples`` are the persona rows of several runs of the SAME day. A person counts
    as stable when every sample has the same action."""
    if len(samples) < 2:
        return None, 0
    by_code: dict[str, list[OrderSide]] = defaultdict(list)
    for rows in samples:
        for d in _judged(rows, cohort):
            by_code[d.persona_code].append(d.order.side)
    people = {c: a for c, a in by_code.items() if len(a) == len(samples)}
    if not people:
        return None, 0
    stable = sum(1 for a in people.values() if len(set(a)) == 1)
    return round(stable / len(people), 4), len(people)


def person_icc(days: Iterable[PersonaDayRecord], cohort: Optional[str] = None) -> Optional[float]:
    """ICC(1) of the action code across days: (MS_between - MS_within) / (MS_between + (k-1) MS_within)
    with k the mean group size. None below two people or two days per person."""
    groups: dict[str, list[int]] = defaultdict(list)
    for d in _judged(days, cohort):
        groups[d.persona_code].append(ACTION_CODE[d.order.side])
    groups = {c: v for c, v in groups.items() if len(v) >= 2}
    if len(groups) < 2:
        return None
    n = sum(len(v) for v in groups.values())
    grand = sum(sum(v) for v in groups.values()) / n
    k = n / len(groups)
    ss_between = sum(len(v) * (sum(v) / len(v) - grand) ** 2 for v in groups.values())
    ss_within = sum(sum((x - sum(v) / len(v)) ** 2 for x in v) for v in groups.values())
    ms_between = ss_between / (len(groups) - 1)
    ms_within = ss_within / (n - len(groups)) if n > len(groups) else 0.0
    denom = ms_between + (k - 1) * ms_within
    if denom <= 0:
        return None
    return round((ms_between - ms_within) / denom, 4)


def ablation_change_share(
    base: list[PersonaDayRecord], ablated: list[PersonaDayRecord], cohort: Optional[str] = None
) -> tuple[Optional[float], int]:
    """Share of people whose action differs between the base run and the run without the paper."""
    b = {d.persona_code: d.order.side for d in _judged(base, cohort)}
    a = {d.persona_code: d.order.side for d in _judged(ablated, cohort)}
    common = sorted(set(b) & set(a))
    if not common:
        return None, 0
    return round(sum(1 for c in common if b[c] != a[c]) / len(common), 4), len(common)


def card_swap_follow_share(
    base: list[PersonaDayRecord], swapped: list[PersonaDayRecord], pairs: list[tuple[str, str]], cohort: Optional[str] = None
) -> tuple[Optional[float], int]:
    """For each swapped pair (A got B's card, B got A's), count the pairs whose base
    actions differed; a pair follows the card when A's swapped action is B's base action
    or B's swapped action is A's base action."""
    b = {d.persona_code: d.order.side for d in _judged(base, cohort)}
    s = {d.persona_code: d.order.side for d in _judged(swapped, cohort)}
    informative = [(x, y) for x, y in pairs if x in b and y in b and x in s and y in s and b[x] != b[y]]
    if not informative:
        return None, 0
    followed = sum(1 for x, y in informative if s[x] == b[y] or s[y] == b[x])
    return round(followed / len(informative), 4), len(informative)


def grounding_share(days: Iterable[PersonaDayRecord], cohort: Optional[str] = None) -> tuple[Optional[float], int]:
    rows = [
        d for d in days
        if d.decision.prompt_version in JUDGEMENT_VERSIONS and d.decision.order_source == "decision"
        and (cohort is None or d.archetype == cohort)
    ]
    if not rows:
        return None, 0
    return round(sum(1 for d in rows if d.decision.grounding_ok) / len(rows), 4), len(rows)


def archetype_ordering(
    runs_days: list[tuple[date, list[PersonaDayRecord]]], prices: list[DailyPrice]
) -> dict[str, Optional[bool]]:
    """Two orderings that must hold for the crowd to be the crowd it says it is."""
    change = {p.date: p.price_change_pct for p in prices}

    def share(arch: str, side: OrderSide, up: bool) -> Optional[float]:
        rows = [
            d for day, days in runs_days for d in days
            if d.archetype == arch and day in change and ((change[day] > 0) if up else (change[day] < 0))
        ]
        return sum(1 for d in rows if d.order.side == side) / len(rows) if rows else None

    fomo_up, caut_up = share("fomo_trader", OrderSide.BUY, True), share("cautious_investor", OrderSide.BUY, True)
    panic_red, meth_red = share("panic_seller", OrderSide.SELL, False), share("methodical_investor", OrderSide.SELL, False)
    return {
        "fomo_buys_up_days_more_than_cautious": None if fomo_up is None or caut_up is None else fomo_up > caut_up,
        "panic_sells_red_days_more_than_methodical": None if panic_red is None or meth_red is None else panic_red > meth_red,
    }


def build_report(
    population_id: str,
    base_runs: list[tuple[date, list[PersonaDayRecord]]],
    audits: list[CrowdRunAudit],
    prices: list[DailyPrice],
    retest_samples: dict[date, list[list[PersonaDayRecord]]] | None = None,
    ablations: dict[date, list[PersonaDayRecord]] | None = None,
    swaps: dict[date, tuple[list[PersonaDayRecord], list[tuple[str, str]]]] | None = None,
    costs_usd: list[float] | None = None,
    cohort: Optional[str] = None,
) -> AgencyReport:
    """Roll every metric into one report. Replays are the caller's job; this only counts."""
    all_days = [d for _, days in base_runs for d in days]
    people = {d.persona_code for d in _judged(all_days, cohort)}
    report = AgencyReport(population_id=population_id, cohort=cohort, n_days=len(base_runs), n_people=len(people))
    report.rule_reproducibility, report.n_rule_evaluated = rule_reproducibility(audits, cohort)
    report.person_icc = person_icc(all_days, cohort)
    report.grounding_share, report.n_grounding_rows = grounding_share(all_days, cohort)
    report.archetype_ordering = archetype_ordering(base_runs, prices)
    base_by_day = dict(base_runs)
    if retest_samples:
        shares, counts = [], 0
        for day, samples in retest_samples.items():
            share, n = test_retest([base_by_day[day], *samples] if day in base_by_day else samples, cohort)
            if share is not None:
                shares.append(share * n)
                counts += n
        report.test_retest = round(sum(shares) / counts, 4) if counts else None
        report.n_retest_people = counts
    if ablations:
        changed, counts = 0.0, 0
        for day, rows in ablations.items():
            if day in base_by_day:
                share, n = ablation_change_share(base_by_day[day], rows, cohort)
                if share is not None:
                    changed += share * n
                    counts += n
        report.ablation_change_share = round(changed / counts, 4) if counts else None
        report.n_ablation_people = counts
    if swaps:
        followed, counts = 0.0, 0
        for day, (rows, pairs) in swaps.items():
            if day in base_by_day:
                share, n = card_swap_follow_share(base_by_day[day], rows, pairs, cohort)
                if share is not None:
                    followed += share * n
                    counts += n
        report.card_swap_follow_share = round(followed / counts, 4) if counts else None
        report.n_swap_pairs = counts
    if costs_usd:
        report.cost_usd_per_day = round(sum(costs_usd) / len(costs_usd), 4)
    return report.judge()


__all__ = [
    "ACTION_CODE",
    "GATES",
    "AgencyReport",
    "ablation_change_share",
    "archetype_ordering",
    "build_report",
    "card_swap_follow_share",
    "grounding_share",
    "person_icc",
    "rule_reproducibility",
    "test_retest",
]
