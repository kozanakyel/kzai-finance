"""Does the main agent pick the right size? Twenty real questions, its first decision only.

The questions and the scoring live in evals/tier_sizing.py and evals/tier_sizing.yaml; this test
runs them inside the suite. Run with ``--paid``.
"""
from __future__ import annotations

import json

import pytest

from app.agents.lead.run import lead_agent
from evals.tier_sizing import first_decision, pass_score, tier_cases

CASES = [(c["question"], set(c["sizes"])) for c in tier_cases()]


@pytest.mark.paid
async def test_the_main_agent_picks_the_right_size(run_state):
    agent = lead_agent()
    rows, spent = [], 0.0
    for question, sizes in CASES:
        decision, usd = await first_decision(agent, run_state, question)
        spent += usd
        tier = (decision or {}).get("tier")
        rows.append((tier in sizes, tier, sorted(sizes), question, (decision or {}).get("reasons", "")))
    for ok, tier, sizes, question, reasons in rows:
        print(f"\n{'ok ' if ok else 'NO '} {tier!s:<15} want {sizes}  {question}\n      {reasons[:220]}")
    score = sum(r[0] for r in rows) / len(rows)
    print(f"\nscore {score:.0%}, spent ${spent:.4f}", json.dumps({"right": sum(r[0] for r in rows), "of": len(rows)}))
    assert score >= pass_score()
