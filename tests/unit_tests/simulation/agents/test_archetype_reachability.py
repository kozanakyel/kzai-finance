"""Every cohort must be able to act in both directions (fixes A1 and A2).

Across the 12 stored runs of 2026-08-15..28 — a +26% uptrend — four of six
archetypes returned zero BUY decisions, and 83% of simulated capital sat in
cohorts that could not buy at all. That is not six personalities disagreeing;
it is a population with one usable side, and every downstream signal inherits it.

Two decision rules caused it, and both are pinned here:

  A1  `methodical_investor` gated BUY on an ABSOLUTE `rsi < 35`. A sustained
      uptrend never visits that level, so its BUY branch was dead code for the
      whole regime while SELL and HOLD stayed live.

  A2  `cautious_investor` gated SELL on an OR of three conditions — one of them
      "high volatility", which is ~always true in crypto — while gating BUY on an
      AND of three. It sold in 12 runs out of 12 and held zero times, against a
      prompt that claims HOLD is "60%+ of cases". The same prompt also
      contradicted itself: high volatility meant "stay out" in one line and SELL
      in another.

These are text assertions on prompt structure, not behavioral claims about the
model. They cannot prove the cohorts now buy — only replaying real contexts can.
What they do is make a silent regression loud.
"""
from __future__ import annotations

import pytest

from ai.prompts.simulation.personality_prompts import PERSONALITY_SYSTEM_PROMPTS


def _decision_rules(prompt: str) -> str:
    """The HOW YOU DECIDE block only.

    Scoped deliberately: every prompt ends with a JSON schema listing all three
    actions, so searching the whole prompt for "BUY" would pass even for a cohort
    with no BUY rule at all.
    """
    start = prompt.index("HOW YOU DECIDE")
    end = prompt.index("WORKED EXAMPLE", start)
    return prompt[start:end]


# ── The population-level invariant ───────────────────────────────────────────

@pytest.mark.parametrize("archetype", sorted(PERSONALITY_SYSTEM_PROMPTS))
def test_every_cohort_addresses_buying(archetype: str) -> None:
    """Every decision block must say something about BUY.

    `panic_seller` satisfies this with "you rarely BUY" — an explicit, in-character
    stance rather than an omission. That distinction is the point: a cohort should
    decline to buy on purpose, never because no rule mentions the possibility.
    """
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS[archetype])

    assert "BUY" in rules, (
        f"{archetype} has no BUY rule at all — it can only sell or hold, whatever "
        f"the market does"
    )


def test_no_cohort_is_silently_sell_only() -> None:
    """The failure mode was four of six cohorts never buying across 12 runs."""
    sell_only = [
        name
        for name, prompt in PERSONALITY_SYSTEM_PROMPTS.items()
        if "BUY" not in _decision_rules(prompt)
    ]

    assert sell_only == [], f"cohorts with no BUY rule: {sell_only}"


# ── A1: methodical_investor ──────────────────────────────────────────────────

def test_methodical_buy_is_not_gated_on_an_absolute_oversold_print_alone() -> None:
    """A second BUY shape must exist, reachable while RSI stays high."""
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["methodical_investor"])

    assert "rsi < 35" in rules, "the deep-oversold branch should still be there"
    assert "price_change_7d_pct is positive" in rules, (
        "no pullback-in-uptrend BUY branch — BUY is unreachable in a trend again"
    )
    assert "not overbought" in rules


def test_methodical_still_buys_weakness_rather_than_chasing() -> None:
    """The fix must not turn a value buyer into a momentum buyer."""
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["methodical_investor"])

    assert "price_change_24h_pct negative" in rules, (
        "the pullback branch must require a down day — buying strength is chasing"
    )
    assert "not chasing" in rules


def test_methodical_prompt_names_the_unreachability_trap() -> None:
    """The reasoning survives in the prompt so the next editor sees the trap."""
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["methodical_investor"])

    assert "unreachable" in rules.lower()


# ── A2: cautious_investor ────────────────────────────────────────────────────

def test_cautious_does_not_sell_on_volatility_alone() -> None:
    """The OR-gate is what emptied HOLD; SELL must now need both conditions."""
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["cautious_investor"])

    assert "Negative macro OR politics/regulatory risk OR high volatility" not in rules, (
        "the three-way OR SELL gate is back — bare volatility will empty HOLD again"
    )
    assert "BOTH conditions, not either" in rules


def test_cautious_routes_bare_volatility_to_hold() -> None:
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["cautious_investor"])

    assert "Elevated volatility BY ITSELF is a reason to HOLD, never to sell" in rules


def test_cautious_prompt_no_longer_contradicts_itself_on_volatility() -> None:
    """One line said high vol -> "stay out", another said high vol -> SELL.

    The model resolved that contradiction as SELL every single run.
    """
    prompt = PERSONALITY_SYSTEM_PROMPTS["cautious_investor"]

    assert "volatility (high vol -> stay out)" not in prompt
    assert "sit on your hands, which is HOLD" in prompt


def test_cautious_declares_hold_as_its_default_branch() -> None:
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["cautious_investor"])

    assert "rule 3 is your default" in rules.lower()
    assert "60%+ of cases" in rules, "the stated HOLD prior must survive"


def test_cautious_keeps_its_defensive_character() -> None:
    """A2 loosens the SELL gate; it must not turn the cohort into a buyer."""
    rules = _decision_rules(PERSONALITY_SYSTEM_PROMPTS["cautious_investor"])

    assert "low-confidence BUY" in rules
    assert "never go all-in on BUY" in rules
