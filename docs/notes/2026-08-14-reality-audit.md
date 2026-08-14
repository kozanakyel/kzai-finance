# Reality Audit — What the stored verdicts actually did against real BTC

**Date:** 2026-08-14 · **Method:** every stored run pulled from Supabase and scored against realized `prices` closes. Deliberately ignores the project's own evaluator policies (engine segmentation, 30-day floor, exclusions). This is an outside audit, not the in-house report.

**Window:** 2026-07-13 → 2026-08-13 · 31 LLM-chain runs, 19 numeric-engine runs, 129 price days.

---

## 0. The market the system was predicting

| | |
|---|---|
| Days | 32 |
| Mean daily return | +0.028% |
| Daily σ | 1.34% |
| Regime mix (±1% band) | UP 6 · **NEUTRAL 19** · DOWN 7 |
| Neutral share | **59%** |
| Total move over the window | **+0.62%** |

The observation window was a dead-flat, range-bound month. This matters in both directions: it is the hardest regime for a directional system, **and** it means "say NEUTRAL every day" was an extremely strong strategy. Any system claiming skill here had to beat ~57–61%.

---

## 1. Directional accuracy — the headline result

### LLM chain, short-term bias @ 1 day (all versions pooled, n=30)

| Predictor | Hit rate |
|---|---|
| **The simulation** | **23.3%** (7/30) |
| always-NEUTRAL | **56.7%** |
| XGBoost | 36.7% |
| persistence | 33.3% |
| always-UP | 20.0% |

`p(≥7 hits | random 1/3) = 0.92` — the result is *worse* than chance, not better.

**Predicted mix:** BULLISH 13 · NEUTRAL 14 · BEARISH 3
**Realized mix:** UP 6 · NEUTRAL 17 · DOWN 7

The system produced 16 directional calls in a month where only 13 days moved more than ±1%, and it distributed them almost independently of what happened.

### Medium-term bias @ 7 days (n=24)

| Predictor | Hit rate |
|---|---|
| **The simulation** | **16.7%** (4/24) |
| always-UP | 37.5% |
| XGBoost | 29.2% |
| always-NEUTRAL / persistence | 25.0% |

### Per prompt version — the newspaper did not fix it

| Version | n | Sim | always-NEUTRAL | persistence | XGBoost |
|---|---|---|---|---|---|
| phase3a-ws4 | 18 | 11.1% | 44.4% | 16.7% | 27.8% |
| phase3c-newspaper | 12 | 41.7% | **75.0%** | 58.3% | 50.0% |

The newspaper version scores higher in absolute terms only because its 12 days were 75% neutral. Against its own contemporaneous baselines it still finishes **last**.

### The numeric engine — the 61% that means nothing

| | n | Hit rate | Predicted mix |
|---|---|---|---|
| short @1d | 18 | 61.1% | **{NEUTRAL: 18}** |
| medium @7d | 12 | **0.0%** | **{BULLISH: 12}** |

The engine's "61.1%" is exactly the always-NEUTRAL baseline's 61.1%, because the engine emitted NEUTRAL on all 18 days. It is a constant, not a forecaster. Its medium-term output is the opposite constant (BULLISH every day) and scored 0/12.

---

## 2. Do the continuous signals carry any information?

Pearson correlation of each stored signal against the forward return, at 1/3/7-day horizons — **21 tests total**.

| Signal | r @1d | r @7d | best p |
|---|---|---|---|
| weighted_capital_flow | −0.099 | −0.211 | 0.311 |
| total_buy_pressure | +0.060 | +0.037 | 0.749 |
| total_sell_pressure | +0.187 | +0.265 | 0.198 |
| herding_direction | −0.090 | −0.217 | 0.296 |
| capital_weighted_herding | −0.131 | −0.214 | 0.305 |
| herding_intensity | +0.265 | +0.338 | **0.092** |
| final_confidence | +0.265 | +0.309 | 0.127 |

**Nothing is significant.** The best p-value across 21 tests is 0.092 — under a pure-noise null, the expected minimum p across 21 tests is ≈0.05, so this is *precisely* what zero signal looks like. Note also that `weighted_capital_flow` and both herding measures carry the **wrong sign** (more buying pressure → slightly lower forward returns).

This is the most important table in the audit. The buy-pressure and herding machinery — the conceptual core of the product — has no measurable relationship with what the market subsequently did.

---

## 3. Game theorist — the trap calls

| Trap type | n | Mean next-1d | Resolved as called (1d) |
|---|---|---|---|
| bear_trap (expects UP) | 11 | −0.08% | **1/10** |
| bull_trap (expects DOWN) | 5 | +0.62% | **0/5** |
| none | 15 | −0.16% | — |

High-conviction calls (probability ≥ 0.60): **1 of 8 resolved** in the called direction. The single hit was 2026-07-13 (bear trap, p=0.82, +3.80% next day) — the first day of the record, and the same day the project's early "42.9% beats all baselines" narrative was built on.

Bull traps were followed by a *positive* mean return; bear traps by a *negative* one. Both are backwards from what the label asserts.

---

## 4. Confidence calibration — inverted

| Confidence bucket | n | Accuracy |
|---|---|---|
| 0.0 – 0.2 | 14 | 50.0% |
| 0.2 – 0.4 | 6 | **0.0%** |
| 0.4 – 0.6 | 4 | **0.0%** |
| 0.6 – 1.0 | 6 | **0.0%** |

**Every single call the system made with confidence above 0.2 was wrong: 0 for 16.** If the true accuracy were even 33%, the probability of 0/16 is ≈0.0015.

The confidence score is not merely uninformative — over this window it is anti-informative. Mechanically the reason is visible: low confidence corresponds to NEUTRAL calls (which are right because neutrality is common), and confidence rises exactly when the system commits to a direction (which is where it fails).

---

## 5. Sign test — is there even a weak directional tilt?

Mean realized return following each stated bias:

| Horizon | said BULLISH | said NEUTRAL | said BEARISH | BULLISH − BEARISH spread |
|---|---|---|---|---|
| 1d | +0.125% (n=13) | −0.163% (n=14) | +0.158% (n=3) | **−0.033%** |
| 3d | −0.009% (n=11) | −0.436% (n=14) | +0.044% (n=3) | **−0.052%** |
| 7d | +0.448% (n=9) | −0.601% (n=12) | +0.514% (n=3) | **−0.065%** |

The spread is **negative at every horizon** — the market did marginally better after BEARISH calls than after BULLISH ones. Not significant (n=3 bearish), but there is no positive tilt to build on.

**Directional-only** (dropping days the market closed inside ±1%): short @1d = 2/6 (33%), medium @7d = 4/8 (50%). Coin flip.

**Naive P&L** (long BULLISH / short BEARISH / flat NEUTRAL, gross of costs): short-bias +1.15% over 16 trades vs buy-and-hold −0.19%; medium-bias −4.19% vs −1.64%. The one positive number comes from 16 trades with a negative sign-test spread, and 16 round trips at ~0.1% cost ≈ −1.6% — net negative. It is noise, not edge.

---

## 6. The personality layer — two of six agents are constants

Across 31 runs, 0 fallback decisions (so this is genuine model output, not degradation):

| Archetype | Action distribution |
|---|---|
| methodical_investor | **HOLD 100%** |
| whale_accumulator | **HOLD 97%** · BUY 3% |
| speculator | HOLD 61% · BUY 26% · SELL 13% |
| cautious_investor | HOLD 58% · SELL 42% |
| fomo_trader | HOLD 45% · BUY 39% · SELL 16% |
| panic_seller | SELL 65% · HOLD 35% |

The Methodical Investor has never once deviated from HOLD in 31 runs. The Whale — the archetype carrying **35% of capital and therefore 35% of price impact** — has moved once. Since `market_impact = capital_share × confidence` and the whale's action is effectively constant, the single largest weight in the pressure aggregate contributes almost no variance. That structurally explains section 2: the aggregate cannot vary informatively when its heaviest component doesn't move.

Runs where all six agents chose the same action: 4/31. So there *is* disagreement — it just doesn't map to anything.

---

## 7. What this means, component by component

| Component | Evidence-based verdict |
|---|---|
| **LLM chain daily verdict** | No predictive value. Worse than always-NEUTRAL by 33 points. Structurally over-produces directional calls in a flat market. |
| **Confidence score** | Anti-informative over this window (0/16 above 0.2). |
| **Buy pressure / capital flow** | r ≈ −0.10, wrong sign, not significant. |
| **Herding (both gauges)** | r ≈ −0.09 to −0.22, wrong sign, not significant. Quantized to 5 possible values at N=6. |
| **Game theorist traps** | 1/8 high-conviction calls resolved. Labels are backwards on average. |
| **Personality agents** | 2 of 6 are constants; the heaviest-weighted one is among them. |
| **Numeric engine forecast** | A constant. Its "61%" is the always-NEUTRAL baseline verbatim. Zero information. |
| **Numeric engine realism** | Genuinely reproduces fat tails/clustering — but weakly (kurtosis 0.86 vs 6.8) and with a fatal flaw (`acf_return_1 = +0.41` vs ≈0: the simulated market is trivially predictable, which real markets are not). |
| **GA** | One real run, NOT MET, never repeated. Produced exactly one durable insight — the parameters are not identifiable from stylized facts alone. That insight is now in hand and does not require further runs. |
| **XGBoost baseline** | 36.7% — the best-performing *model* in the system, and it is the throwaway baseline. |
| **The audit apparatus itself** | The one component that unambiguously worked. Append-only storage + no-backfill + nullable stats made this entire audit possible in 20 minutes, with no hindsight leakage. |

---

## 8. Honest interpretation

**What is not a fair criticism.** n=30 in a +0.62%/month market is a small, hard sample. A good system could look bad here. Multiple-testing and small-n caveats cut both ways, and the early "42.9% beat all baselines" number was equally meaningless.

**What survives the caveats anyway:**

1. The failure is not just "no edge" — it is **directionally worse than the laziest baseline**, across both prompt versions, at both horizons, on every baseline comparison. That is a consistent pattern, not one unlucky draw.
2. The failure has a **structural, diagnosable cause**, visible in section 6: ask six LLM agents "what would you do?" and they will always produce opinions; the aggregation converts those opinions into a directional verdict; and there is no mechanism with real mass that says "nothing is happening today." The system manufactures signal from a flat tape. More days will not fix this; a redesign might.
3. The **whale-is-constant** finding is a genuine architecture bug, not a sample-size artifact. 35% of the price-impact weight has been effectively frozen for the entire history of the project. Every pressure aggregate ever computed was missing its largest source of variance.
4. The **confidence inversion** (0/16) is significant on its own terms and is the most user-hostile property a forecasting product can have.

**On the original goal.** The stated aim was never "beat the market" — it was to build a simulation environment that behaves like a market. Judged on *that*: the engine reproduces two stylized facts weakly and violates a third badly (`acf_return_1`), and the six-agent layer does not behave like a heterogeneous population (two constants, no correlation with reality). So the simulation goal is partially met at the statistical layer and unmet at the behavioral layer.

---

## 9. What I would actually do

**Cut, without hesitation:**
- **The GA.** It has yielded one insight, already extracted. Each further run costs ~45 minutes to produce a parameter set nobody will ship. Keep the code as a research artifact; stop treating "get a MET" as a goal.
- **The daily numeric forecast.** A constant presented as a second opinion is worse than no second opinion.
- **Any customer-facing accuracy claim.** Not "caveat it" — remove it.

**Fix before anything else, if continuing:**
- The whale/methodical constancy. This is a real bug with a large blast radius and it invalidates the interpretation of every stored pressure number.
- The neutral-band problem: the vote must be able to say "no call" with real probability mass.

**Keep, because it is the only thing that demonstrably worked:**
- The measurement apparatus — append-only log, no-backfill, nullable statistics, versioned records. It let an outside audit falsify the product's central claim in an afternoon, using the project's own data, with no hindsight. Most commercial systems in this category structurally cannot be audited this way.

**The honest publishable result** is not "we built a behavioral crypto ABM." It is: *"we built one, instrumented it honestly, and measured that its behavioral aggregates carry no forward information — here is the architecture, the data, and the diagnosis."* Negative results with this quality of instrumentation are rare and genuinely useful to the field. That is a real contribution and it is available today, at zero further cost.

**Is it investable as a product?** On this evidence, no. There is no measured edge, the confidence signal is inverted, and the core aggregates are uncorrelated with outcomes. As a *research vehicle and an engineering education*, it has already paid for itself.

---

## 10. Transferable lessons for the next project

1. **Test the null before building the system.** "Always NEUTRAL" scores 57% in this market. That number was computable on day one from historical prices, in five lines, for $0. Knowing the bar is 57% — not 33% — reframes the entire product thesis before 178 modules exist.
2. **LLMs always have an opinion.** Any architecture that asks a model "what would you do?" and aggregates the answers will manufacture conviction from noise. If you build one, the "no signal" branch needs real probability mass and must be tested explicitly.
3. **Validate intermediate layers, not just the final output.** A 5-line query on day 3 would have revealed that the Methodical Investor always says HOLD. Instead it ran for a month inside a nine-call chain, weighted at 30% of capital.
4. **Complexity is not information.** 9 LLM calls, 384 agents, 29 genes, six archetypes — and r ≈ 0.1 against reality. The simplest component in the system (XGBoost, 9 features) is also the most accurate.
5. **Build the scoreboard first.** This project's single best decision was persisting verdicts append-only before it had anything worth persisting. It is why the truth arrived in 25 days rather than after two years of narrative.
6. **A small sample cannot support a good number *or* a bad one — but it can support a structural finding.** The 23% hit rate is noisy; "the whale never moves" and "0/16 confident calls" are not. Look for structural facts, which stabilize far faster than performance metrics.
7. **Beware calibration-by-construction.** The realism criterion (kurtosis > 0, abs-ACF > 0) was a *sign* test, so it passed at 1/8th the target magnitude while a third stylized fact was violated. Pre-register magnitudes and violations, not just signs.

---

*Method note: scored with the project's own ±1% band, one run per (date, engine) keeping the latest, forward returns from the `prices` table. No hindsight — every verdict was stored before its outcome existed. Scripts in the session scratchpad; no project code or data was modified by this audit.*
