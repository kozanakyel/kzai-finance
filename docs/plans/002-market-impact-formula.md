# Plan 002 — Market Impact Formula Correction

> **Status:** ✅ Shipped · **Date:** 2026-07-19 · **Cost:** $0.00 (zero LLM calls)
> **Type:** Decision record — a correction to a Phase 2 simulation invariant, not a roadmap slice.
> **Changes simulation output.** Any `SimulationResult` produced before this date used the old weighting.

---

## 1. What changed

```diff
- market_impact = population_share × capital_share × confidence
+ market_impact = capital_share × confidence
```

One line in `ai/agents/simulation/financial_personality_agent.py`, applied after the
LLM response is parsed. `population_share` remains a live field on
`FinancialPersonalityProfile` — it is passed to the LLM as context and narrated in the
personality prompts ("you are 25% of participants"). It is simply no longer an impact
multiplier.

---

## 2. Why the old formula was wrong

`capital_share` is a cohort's share of **total market capital**, not capital per member:

* `ai/config/simulation_config.py` states both `population_share` and `capital_share`
  sum to 1.0 across the six archetypes.
* `ai/prompts/simulation/personality_prompts.py` tells the whale agent verbatim it is
  "3% of participants (smallest group), 35% of capital (LARGEST capital holder)".

Cohort size is therefore already inside `capital_share`. Multiplying by
`population_share` again squared the population weighting, so a cohort was penalised
*precisely for being small* — the opposite of how capital concentration works.

| Archetype | pop | cap | **old** weight | **new** weight | capital per member |
| :-- | --: | --: | --: | --: | --: |
| whale_accumulator | 0.03 | 0.35 | **6.9 %** (tied last) | **35.0 %** (largest) | 11.67 |
| methodical_investor | 0.20 | 0.30 | 39.2 % | 30.0 % | 1.50 |
| cautious_investor | 0.30 | 0.15 | 29.4 % | 15.0 % | 0.50 |
| fomo_trader | 0.25 | 0.10 | 16.3 % | 10.0 % | 0.40 |
| speculator | 0.15 | 0.07 | 6.9 % | 7.0 % | 0.47 |
| panic_seller | 0.07 | 0.03 | 1.4 % | 3.0 % | 0.43 |

Under the old weighting the most risk-averse cohort — the one whose own prompt says it
"holds cash in uncertainty" — carried **4× the price influence of the whale**, the
archetype documented as the one that "moves markets".

Three independent parts of the repo already asserted the corrected behaviour:

1. **`README.md`** claimed the formula "ensures that a Whale (3% of traders, 35% of
   capital) outweighs 10× as many FOMO Traders … when confidence levels are equal."
   It never did: 0.03 × 0.35 = 0.0105 against 0.25 × 0.10 = 0.025.
2. **ROADMAP M2** specifies a power-law capital distribution (Pareto α ≈ 1.5) for the
   numeric engine. A power law means a few holders dominate price impact — which the
   old formula actively suppressed.
3. **The test file contradicted itself.** `test_whale_impact_vs_fomo` documented
   FOMO > whale as correct behaviour, while `test_whale_impact_with_high_confidence`
   asserted the reverse. The latter was arithmetically unreachable: the pop×cap gap is
   2.38× and confidence is capped at 1.0, so no confidence value could close it.

---

## 3. What it changes in practice

Scenario: retail euphoria while the whale distributes into it — the classic bull-trap
setup, and precisely the pattern the product exists to surface ("avoid being the exit
liquidity"). FOMO, speculators and cautious investors BUY at 0.7 confidence; the whale
SELLs at 0.7; methodical and panic cohorts HOLD.

| | buy | sell | hold | capital flow | verdict |
| :-- | --: | --: | --: | --: | :-- |
| **old** `pop × cap × conf` | 0.526 | 0.069 | 0.406 | **+0.196** | **bullish**, strength 0.77 |
| **new** `cap × conf` | 0.320 | 0.350 | 0.330 | **−0.051** | **neutral**, net outflow |

The old weighting sided with the retail crowd and reported capital *inflow* while the
largest capital holder was selling into that crowd. The correction makes the whale's
distribution visible in the aggregate, which is the entire point of the simulation
layer.

Expect broadly: whale-led signals now dominate, cautious/FOMO retail noise is damped,
and `weighted_capital_flow` tracks where the money actually is.

---

## 4. Alternative considered

`capital_share × |capital_flow_score|` — impact as capital *actually deployed*, since
the prompt defines `capital_flow_score` as "the signed INTENSITY of capital you deploy
THIS step … not a copy of confidence". Economically this is the closest match to the
M2 excess-demand price update `p_{t+1} = p_t(1 + a(D−S))`.

Not adopted now: `PopulationSimulationAgent._compute_aggregates` already computes
`weighted_capital_flow` as `Σ market_impact × capital_flow_score`, so folding flow into
`market_impact` would square the flow term. Revisit when the M2 numeric engine replaces
this aggregation, where deployed capital is the natural primitive.

---

## 5. Files touched

| Area | File |
| :-- | :-- |
| Formula | `ai/agents/simulation/financial_personality_agent.py` |
| Docstring / comment | `ai/agents/simulation/population_simulation_agent.py`, `ai/schemas/simulation/personality.py` |
| Tests | `tests/unit_tests/simulation/test_population_math.py` (impact tests rewritten + regression guard), `tests/unit_tests/simulation/agents/test_financial_personality_agent.py` |
| Docs | `AGENTS.md`, `ai/agents/simulation/AGENTS.md`, `ai/schemas/simulation/AGENTS.md`, `README.md`, this file |

Verification: `tests/unit_tests/simulation` + `tests/integration_tests/simulation` — 55 passed,
zero LLM calls.

New regression guards worth keeping:

* `test_population_share_does_not_affect_impact` — inflating `population_share` to 0.90
  must not move the result, so the double-count cannot silently return.
* `test_impact_ranking_follows_capital_share` — at equal confidence the impact ordering
  must equal the capital ordering, with the whale first.
* `test_total_impact_at_full_confidence_is_one` — `capital_share` sums to 1.0, so
  unanimous full conviction equals the whole market.
* `test_whale_outweighs_fomo_even_at_lower_confidence` — the whale prompt deliberately
  caps whale confidence at 0.5–0.7, so the asymmetry has to survive that handicap.

---

*For informational purposes only. Not financial advice.*
