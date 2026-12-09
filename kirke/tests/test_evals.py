"""The eval datasets load and their evaluators score right. No model is called."""
from __future__ import annotations

from evals import tier_sizing
from app.documents.types import Tier
from typing import get_args


def test_tier_sizing_dataset_loads_with_known_tiers():
    cases = tier_sizing.tier_cases()
    assert len(cases) == 20 and 0 < tier_sizing.pass_score() <= 1
    known = set(get_args(Tier))
    assert all(set(c["sizes"]) <= known and c["question"].strip() for c in cases)


async def test_tier_sizing_scores_an_acceptable_tier():
    dataset = tier_sizing.dataset()
    picks = {c["question"]: c["sizes"][0] for c in tier_sizing.tier_cases()}
    picks[tier_sizing.tier_cases()[0]["question"]] = "long_report"   # one wrong pick

    async def decide(question: str) -> dict:
        return {"tier": picks[question]}

    report = await dataset.evaluate(decide, progress=False)
    right = sum(1 for case in report.cases if all(a.value for a in case.assertions.values()))
    assert right == 19
