# Evaluation of the 29 Report Notes — 2026-08-13

Prepared against three evidence sources: the 126-page **Complete Project Report** (v2, 2026-08-07), the **live codebase** (file:line verified today), and the **live Supabase DB** (queried today). Each note gets the evidence first, then three verdicts: **Finance** (financial expert), **AI/Eng** (AI engineer), **Biz** (business developer), and a one-line decision.

---

## Fresh evidence that frames everything (queried 2026-08-13)

These four facts from today's DB change how several notes should be answered:

1. **The numeric engine (engine-numeric-v2) has said NEUTRAL short-term every single day since 08-01** (12 of 12 days), with `hold_fraction ≈ 92%`, `p_neutral ≈ 0.42–0.56`, and **medium-term = bullish every single day**. It is currently a near-constant forecaster. The LLM chain, by contrast, varies (bearish/neutral/bullish, confidence 0.056–0.63).
2. **The calibration table holds exactly two rows, ever**: one real Binance run (NOT MET, 07-25) and one `fake:default` smoke run (MET, 07-25). No calibration has been run since. Every daily engine forecast since 08-01 therefore runs on the **default θ** (`theta_source = "default-theta"`, main.py:1543-1555).
3. **Herding values are quantized at multiples of 1/6**: the DB shows only 0.0, ±0.1667, ±0.3333 for headcount herding — arithmetic proof of the N=6 limitation. `dominant_emotion` has been `"uncertainty"` every day for 15+ days (a stuck output). `capital_weighted_herding` does vary continuously (−0.20 … +0.20).
4. **2026-08-04 is missing entirely** — no simulation run, no engine row, no newspaper. This is a **post-retry-fix cron gap**: both the 18:05 and the 21:00 task failed silently. The report's own sentence applies: "any post-fix gap means the retry isn't enough." The dead-man's-switch is no longer hypothetical.

Three code findings from today's verification pass (no changes made):

- **Bug — broken baseline on numeric rows**: `_build_engine_map_context` (main.py:1313-1324) builds the snapshot without `prediction=`, so every `engine-numeric-*` row stores `ml_prediction="NEUTRAL"`. `evaluate --engine engine-numeric-v2` therefore scores an "XGBoost baseline" that is really an always-NEUTRAL forecaster.
- **Silent feature shift**: when the price provider has no taker split (yfinance/CCXT), `buy_sell_ratio` defaults to `1.0` (ai/agents/price_agent.py:124) while a real Binance day is ~0.5. That is a distribution shift in an XGBoost feature whenever the provider falls back.
- **Stale version strings in docs**: ROADMAP.md:257 and plans/004 still say `phase3a-ws4`; ai/engine/AGENTS.md:58 still says `engine-numeric-v1`.

---

## Note 1 — Re-evaluate features against the five expert recommendations

**Evidence.** The five one-liners (report §1.5) map onto the consolidated action list (§60). Rescored today: of the five, only the newspaper work (which makes the professor's fidelity experiment cheap) has landed. The B2B spec (#16), delta line (#5), explainers (#3), fidelity experiment (#13), impact-function work (#15), and identifiability study (#7) are all still open.

- **Finance:** The quant's point is the strongest financially: the identifiability result is the only asset here that appreciates without market risk. A hit rate can land at coin-flip; "which ABM parameters are learnable from stylized facts" cannot be devalued by a bad month.
- **AI/Eng:** The panel converges on one build priority from three directions: **price-formation microstructure and acf_return_1 before any new agent capability**. Chen (arXiv:2606.23158) is a decisive negative result — evolving agents toward realism fails. Every note below that proposes new agent types (YouTube personas, more archetypes) should be read against this.
- **Biz:** The two cheapest items on the entire list — waitlist form (15 min) and the delta line (half a day) — are still unshipped. The B2B wedge is being under-explored relative to its evidence base (institutional = 63% of market; the empty-category counter-argument favors selling components, not subscriptions).

**Decision:** Adopt the panel's synthesis as the working plan: (1) freeze the LLM-chain contract, (2) do the cheap product items (delta line, explainers, waitlist), (3) put research effort into acf_return_1 + identifiability, not new agents, (4) send the one-page B2B spec.

---

## Note 2 — Numeric engine + GA: unclear what they do; re-evaluate or cut and focus on simulation

**Evidence.** Today's DB: the engine forecast is NEUTRAL 12/12 days short-term and bullish 12/12 days medium-term — near-zero daily information content. It runs on default θ (no MET calibration exists). The GA has run exactly once on real data (NOT MET). The engine's actual achievement is the realism result (kurtosis +0.86, positive abs-ACF at all lags, verified on 4 seed bases) — a statistical claim about the *simulation being market-like*, not a forecasting capability. The playground page itself says: "it does not predict price direction."

- **Finance:** The daily engine verdict, as a product signal, is currently worthless — a constant NEUTRAL/bullish pair carries no tradeable or explanatory content. But the engine as *validation apparatus* is the only thing separating this product from "a nicely narrated prompt chain." Kill the daily verdict and you lose nothing; kill the engine and you lose the "statistically validated simulation" claim entirely — which is the moat.
- **AI/Eng:** The confusion is a role confusion, and the fix is naming roles, not deleting code. The engine has two jobs conflated: (a) **realism laboratory** (reproduce stylized facts — its real job, partially succeeding), (b) **daily forecaster** (bolted on in plan 010 — failing, because a symmetric θ + ±1% threshold + 92% hold fraction structurally yields NEUTRAL). Keep (a), demote or suspend (b). Note the engine costs $0/day to run, so "suspending" the forecast is a product decision, not a cost decision.
- **Biz:** The customer-facing story ("two independent engines, and their agreement is information") only works if both engines produce varying output. A secondary line that always reads "NEUTRAL, differs" is anti-marketing. Remove it from customer surfaces until the engine forecast has variance; keep accruing rows silently if you want the eventual cross-engine agreement study.

**Decision:** Do **not** delete `ai/engine/` or the GA. Reframe: engine = research/validation layer (realism, identifiability paper, fidelity experiments); the daily `engine-forecast` step can keep writing rows at $0 for the eventual agreement study, but stop presenting it as a second opinion until it produces one.

---

## Note 3 — Keep weekly cadence; remove numeric/GA?; expand simulation (YouTube personas? Markov states? drop decision trees from comparison?)

**Evidence.** Weekly cadence caught the fake-θ incident within days — it has already paid for itself. On the sub-questions:

- **Weekly reports: keep, unconditionally.** (Finance/AI/Biz unanimous — it is the audit mechanism and the customer-facing cadence.)
- **Numeric/GA removal:** see Note 2 — demote from product, keep as research.
- **YouTube-profile personas** (extract real people's profiles from transcripts, build matching agents):
  - **Finance:** Adds narrative appeal, zero measurable validity. You cannot validate that "agent-X behaves like influencer-X" — there is no ground truth, and it invites exactly the construct-validity critique the professor already made about the six archetypes (biases narrated, not measured). Fix measurement first.
  - **AI/Eng:** Technically feasible (BrightData YouTube service exists, transcript pipeline works). But it is an *agent-sophistication* investment, and Chen 2026's negative result says that budget is better spent on price formation. If you want information diversity, the newspaper sections already deliver differential exposure — the measurable version of the same idea.
  - **Biz:** Modeling *named real individuals* is a legal/reputational hazard ("simulated @influencer says buy" is a defamation and regulatory magnet). A generic "Influencer/Social-amplifier" archetype grounded in the social_pulse section would capture 80% of the value with none of the risk — but only add it after the fidelity experiment can measure whether archetypes react differentially at all.
- **Markov state for the LLM chain** (differentiate results via state):
  - **AI/Eng:** This is actually a good, cheap idea in one specific form: the LLM chain is currently **memoryless day-to-day** — each verdict stands alone. Carrying yesterday's stance/state (e.g., each archetype's previous action, or a small persistent state machine per archetype) would create hysteresis, enable the "what changed since yesterday" delta line (PM's #1 item), and is behaviorally justified (anchoring, disposition effect). Caution: it changes the context contract → engine-version bump → clock restart. Design it now, ship it **after** the 30-day floor (~31 Aug), as one batched breaking change.
- **Dropping XGBoost ("decision trees") from the comparison:**
  - **Finance:** No. Baselines are the product's honesty spine. "Never report a hit rate without its baselines" is repo law, and XGBoost is the "our own simpler model" baseline — removing it is exactly what a black-box competitor would do. If it embarrasses the simulation, that is the system working.
  - **AI/Eng:** Note the discovered bug: on numeric rows the XGBoost baseline is fake (always NEUTRAL). Fix that instead of removing the baseline.

**Decision:** Keep weekly. Skip YouTube personas (or genericize later). Prototype chain-memory/state as the post-freeze breaking change. Keep XGBoost as baseline; fix the numeric-row echo bug.

---

## Note 4 — Remove the versioning system?

**Evidence.** The full audit: two constants (`SIMULATION_ENGINE_VERSION`, `ENGINE_FORECAST_VERSION`), ~15 read sites, all reading rather than restating. The versioning system is what made the fake-θ quarantine possible (v1 rows isolated behind segmentation) and what keeps incomparable prompt eras from polluting one hit rate.

- **Finance:** Versioning **is** the track record's chain of custody. Without segmentation, the 07-25→07-31 fake-θ days would be silently mixed into the current record — the exact "trust me" behavior the product exists to oppose. GIPS-style composite discipline requires it.
- **AI/Eng:** The burden is not the mechanism (2 constants, cheap); it is the **cadence of bumps** — three in five days in August, each restarting the clock. The report says it precisely: "the version discipline is correct; the cadence of breaking changes now needs to slow down." Also: six docs hardcode stale version strings (ROADMAP.md:257, plans/004:51, ai/engine/AGENTS.md:58, docs/README.md:84…) — clean those, don't remove the system.
- **Biz:** The 30-day credibility floor (~31 Aug) only arrives if no further bump lands. Every removal/simplification idea that touches prompts or context shape costs ~30 days of credibility. That is the real price list to evaluate all other notes against.

**Decision:** Keep versioning exactly as is. The action is a **freeze**, not a removal: no breaking change to the LLM chain until ≥30 scored days accrue. Batch all desired breaking changes (chain memory, sentiment consolidation, rule edits) into one future bump.

---

## Note 5 — End numeric-engine versioning; is Binance volume actually needed?

**Evidence (verified).**
- The numeric engine consumes **zero exchange volume** — no volume, taker split, or order-book data anywhere in `ai/engine/` (grep-verified). Its demand/supply are synthetic (capital × state intensity).
- `SimulationContext` has **no volume field at all**; personality/MM/GT prompts never mention volume.
- XGBoost uses **2 of 10 features** from volume: `volume` and `buy_sell_ratio` (ai/ml/feature_engineering.py:62,64). Binance is the *only* provider with the taker buy/sell split; on fallback, `buy_sell_ratio` silently defaults to 1.0.
- The provider-independence study (report §9.4) proves the statistics layer is indifferent: switching providers moves the fingerprint ~700× less than a regime change.

- **Finance:** Buy/sell taker ratio is a genuinely informative microstructure feature in principle, but as implemented it feeds only one baseline model, with a silent distortion on fallback days. Its marginal value to the *simulation product* is ~zero today.
- **AI/Eng:** If the scope is simulation-only, Binance is droppable: `PRICE_PROVIDER_ORDER=yfinance,ccxt` runs the whole pipeline key-free (and unlocks GitHub Actions — Note 7). If you keep XGBoost as a baseline, either keep Binance or accept that `buy_sell_ratio` becomes a constant (and ideally retrain feature list without it — a breaking change to the baseline, which should be versioned too).
- **Biz:** Key-free operation removes a vendor dependency and a geo-blocking constraint. That is worth more than the taker-ratio feature is currently delivering.

**Decision:** Binance is **not required** for the simulation or the engine. Decision point is XGBoost's feature set only. Do not end engine versioning (see Note 4) — but freezing `engine-numeric-v2` (no more bumps) while it accrues silently is sensible.

---

## Note 6 — Six archetypes: add more vs variations within one? How to professionalize the newspaper?

**Evidence.** The numeric engine *already implements* "variations within an archetype": 384 agents, per-agent Pareto capital, per-agent state, within-cohort heterogeneity. The LLM chain has one representative mind per archetype by design (interpretability). The newspaper runs healthy: 6/6 sources every day since 08-01, nullable themes working (08-13 had `market_analysis: null`).

- **Finance:** Six is the right number for the interpretive layer — the professor said so explicitly ("enough for heterogeneity, few enough to interpret"). More archetypes dilute the story and multiply LLM cost 1 call per archetype without adding statistical power (the statistics come from the 384-agent engine, not the 6 minds).
- **AI/Eng:** The highest-value expansion of the archetype system is not *more* archetypes but **measured** archetypes: the fidelity experiment (vary one newspaper section, hold the market constant, measure which cohorts move) — now cheap because of the per-archetype slices. That converts the archetypes from narrated to measured; nobody in the LLM-agent finance literature has published such a report card. Second: multi-model ablation (same simulation across 3 LLMs) — "which LLM" is now a modeling assumption (Machine Spirits, 2026).
- **Biz — professionalizing the newspaper:** Real needs exist (this is the B2B-relevant artifact — newsletters and desks buy differentiated news synthesis). Concrete upgrades, in order of value: (1) **cross-source confirmation scoring** — the design doc's own purpose ("if 4 of 6 sources agree, confidence is high") is *not yet a numeric output*; add a per-claim confirmation count / unverified flag at distillation time ($0 extra, same call). (2) A **derivatives/positioning theme** (funding rates, OI, liquidations — the CoinGlass-shaped data the report notes "nobody models"): this is the crypto-native section the paper lacks, and the natural input for the trap thesis. (3) Source-health trending (already stored: `sources_ok/total`) surfaced on page 9. Caution: changing digest *shape* consumed by prompts is a breaking change; adding new nullable fields to the stored digest is additive.

**Decision:** Do not add archetypes. Fund the fidelity experiment + 3-LLM ablation. Professionalize the newspaper via confirmation scoring and a derivatives theme, as additive/nullable fields.

---

## Note 7 — Use GitHub Actions for the cron?

**Evidence.** The report records why Task Scheduler was chosen: Binance geo-blocks US IPs and GH Actions runners are US-based (§34). The 08-04 gap (found today) proves the current setup still fails silently even with the 21:00 retry.

- **AI/Eng:** GH Actions becomes viable the moment the provider order drops Binance (Note 5): `PRICE_PROVIDER_ORDER=yfinance,ccxt` is key-free and geo-agnostic. Scheduled workflows + secrets for the LLM keys + the Supabase pooler string works. Two caveats: GH scheduled workflows can start late (up to ~15-60 min under load) — fine for an 18:05 daily job with a no-backfill rule, but set the schedule earlier than the deadline; and a repo must be active (scheduled workflows pause after 60 days of repo inactivity — a silent-death mode *worse* than Task Scheduler unless monitored).
- **Finance:** The real requirement is not *where* the cron runs, it is that **a missed day is an unrecoverable loss and nothing alerts on double failure**. 08-04 is now permanent. Whatever runner you choose, the dead-man's-switch (healthchecks.io-style ping, or a GH Action that alerts if no new row by 22:00) is the #1 item on the consolidated action list and remains open.
- **Biz:** A cloud cron also removes the "laptop must be on" operational fragility, which matters the day you have a single paying customer.

**Decision:** Yes — worth doing, *paired with* the provider-order change and, more importantly, a double-failure alert. The alert matters more than the migration.

---

## Note 8 — Does the newspaper extract sentiment? Is it given to personality types?

**Evidence (verified).** No. `NewspaperDigest` is six **nullable text fields** — no numeric score anywhere (ai/schemas/crypto/newspaper_digest.py:25-41; DB digest confirmed: themed prose only). Personality agents receive only their themed **text slices** (the agent pops `newspaper_digest` and substitutes `newspaper_sections`). Numeric sentiment comes from the *separate, still-running* pipeline: Perplexity news → **OpenAI gpt-5-mini scoring** → five scores (`politics/fed/trader/bitcoin/overall`), which feed `SimulationContext.sentiment*` (nullable) and 5 of 10 XGBoost features. Confirmed live: sentiments rows exist daily through 08-13.

- **AI/Eng:** So the archetypes today get *qualitative* differential information (their sections) plus *one shared quantitative* sentiment set. If you want per-theme sentiment, the distillation call can emit it in the same call at $0 extra — but injecting new numeric fields into personality prompts is a breaking change (version bump). Adding scores to the **stored digest only** (not prompts) is additive and enables the fidelity experiment to quantify section content.
- **Finance:** Per-archetype sentiment scores would also let you test the "sentiment is not monotone" thesis (fear ≠ bearish near capitulation) — currently written down but unimplemented (report §8.4). That is the more interesting use than feeding raw scores to agents.

**Decision:** Current state: no sentiment in the paper, by design. Add per-theme scores to the stored digest (additive, $0) now; defer prompt exposure to the post-freeze bump.

---

## Note 9 — Do the VPC, XGBoost, GA, and numeric engine answer any actual customer question?

**Evidence.** Mapping to the Value Proposition Canvas fit tracker (report §48.3):

| Component | Customer question it answers | Fit |
|---|---|---|
| XGBoost | "Can you beat your own simpler model?" (pain 1: black-box accuracy) | Direct — as a **baseline**, not a product |
| Numeric engine | "Is your simulation statistically credible?" (gain: credible simulation) | Indirect — a 🟡 in the fit tracker; no customer asks for kurtosis |
| GA | Same credibility gain + "are your parameters honest?" | Indirect — its NOT MET is a **trust artifact**, not a feature |
| VPC itself | It is the map, and notably it survived unchanged into the website copy | Working |

- **Finance:** Customers ask *why is the market moving, am I exit liquidity, can I audit you*. Those are answered by the simulation chain + herding divergence + track record. The engine/GA answer the *meta*-question ("why should I believe your simulation is a market?") — asked by exactly the skeptical reviewer, journalist, or B2B partner who decides whether the product is credible. They serve credibility, not daily utility.
- **Biz:** That means their correct surface is the **write-up, the methodology page, and the B2B pitch** — not the daily verdict card. This is consistent with Notes 2/3: demote from daily product, elevate in credibility marketing.

**Decision:** All four answer real questions, but only XGBoost-as-baseline answers a *daily* customer question. Reposition engine+GA as credibility assets.

---

## Note 10 — Keep herding computation and heterogeneous agents active

**Evidence.** Agreed, and the DB adds nuance: headcount herding is quantized (±0.1667) and low-information at N=6, but `capital_weighted_herding` varies continuously and is the actual trap-detection signal (crowd-vs-capital divergence, e.g. 07-31: head −0.33 vs capital −0.199 both bearish; the interesting days are when they split). `dominant_emotion` stuck at "uncertainty" for 15 days is worth investigating (prompt or aggregation issue — it derives from six LLM emotions).

**Decision:** Keep both — they are the core differentiator. Surface *divergence days* explicitly (that is the delta-line content), and check why `dominant_emotion` never moves.

---

## Note 11 — Every market-structure component must be computed and appear in the outputs

**Evidence.** Component-by-component status against the formula (report §4.1):

| Component | Status | Where |
|---|---|---|
| Heterogeneous agents | ✅ | 6 archetypes (LLM) / 384 agents (engine) |
| Wealth distribution | ✅ | Pareto within cohort, capital_shares genes |
| Strategy differences | ✅ | trait vectors → propensities (not topology) |
| Memory | ✅ | per-archetype EWMA memory windows (genes 13-18) |
| **Learning** | ❌ | none in-model; GA is *offline* calibration (the Vriend critique, named in §10.5) |
| Herding | ✅ | imitation channel + threshold; measured twice |
| Price formation | 🟡 | asymmetric impact — works but simplified; **the** priority per Chen 2026 |
| Calibration | 🟡 | GA shipped, first real verdict NOT MET |

Also absent, per the project's own teardown: network topology (Tedeschi) and self-referential feedback (Challet).

- **AI/Eng:** The honest answer is that the checklist is ~6/8, and the two weak cells (learning, price formation) are exactly where the literature says value lies. Don't build learning agents next (Chen's negative result); build the price-formation upgrade (toward Farmer–Joshi's full form or a toy order book) — it plausibly fixes acf_return_1 and the kurtosis magnitude at once.
- **Finance:** "Appears in outputs" is mostly satisfied — realism report prints per-metric gaps. What's missing is a single page that shows this table: component → mechanism → measured consequence. That is cheap and is exactly what a reviewer will ask for.

**Decision:** Adopt this table as the canonical status map; next scientific unit of effort goes to price formation, not to the missing "learning" cell.

---

## Notes 12 & 15 — Population vs capital distribution is static; how to get real, dynamic numbers? Can wallet data identify archetypes?

**Evidence.** Shares are static constants in `ai/config/simulation_config.py:53-138` (pop: .25/.20/.03/.30/.15/.07; capital: .10/.30/.35/.15/.07/.03), copied as GA gene defaults. The report itself lists this as unverified ("reasoned defaults, not measured values", Appendix E) and action #14.

- **Finance — where real numbers exist:**
  - **Capital shares:** on-chain supply distribution by balance cohort is directly measurable (Glassnode supply-by-balance bands; BitInfoCharts rich list; entity-adjusted holdings). Academic anchors: Kondor et al. (2014) on Bitcoin wealth distribution ("Do the rich get richer?"), Meiklejohn et al. (2013) address clustering, and Glassnode's entity-adjustment methodology. Whale ≈ entities >1k BTC is a published, defensible bound — this immediately fixes the GA's 25.6%-whales failure mode via data-defensible gene bounds.
  - **Population shares:** much harder — addresses ≠ people, exchange users invisible on-chain. Best available proxies: exchange user studies, a16z active-user data, survey-based segmentation. These justify *bounds*, not point estimates.
  - **Behavior→archetype from wallet flows:** feasible as research: features like holding period, buy-into-drawdown vs chase-into-rally, realized-loss selling (SOPR-style), size percentile → cluster into behavioral cohorts. Nansen's "smart money" labeling is the commercial precedent. This is a genuinely publishable extension ("empirically grounded archetype shares for a crypto ABM") but it is a multi-week project.
- **AI/Eng:** Make shares **slowly-varying data, not daily-dynamic**: a monthly refresh from on-chain cohort data, stored versioned (like θ), never silently. Daily-dynamic shares would confound the track record (you couldn't tell whether a verdict change came from the market or from the population estimate) and violate the mapper's own principle: "a news day changes crowd behaviour, not who the crowd is."
- **Biz:** "Our population is measured from on-chain data, refreshed monthly, here's the method" is a differentiating sentence no competitor can copy in a weekend.

**Decision:** Phase 1 (days): use on-chain cohort data to set **bounds** for the GA genes and to sanity-check the static defaults. Phase 2 (weeks, optional research): wallet-behavior clustering → measured shares, refreshed monthly as a versioned artifact.

---

## Note 13 — Is the success criterion inside or outside the numeric engine? Does it need volume/Binance?

**Evidence (verified).** The criterion (10 replications, excess kurtosis > 0, positive abs-ACF at lags 1/5/10/20, distance printed) is the **engine's own exit criterion**, computed by `main.py engine-realism` on the engine's synthetic returns against real BTC **closes only**. The engine consumes zero volume data (grep-verified); the reference fingerprint needs only closes from *any* provider (§9.4 proved provider-irrelevance). Buy/sell ratio and Binance are irrelevant to this criterion.

**Decision:** It is engine-internal, reported (never asserted) by the CLI, and fully provider-independent. No Binance dependency. Nothing to change.

---

## Note 14 — Should we change/remove any of the six epistemic rules (baselines etc.)?

**Evidence.** The six rules quoted (never claim MM intent; scenarios not futures; nullable statistics; hit rate with baselines/denominator/exclusions; report-never-assert; append-only verdicts). Each traces to a real incident or a real failure mode (fake-θ, the 0.895 clustering-from-rounding bug, the pre-fix MET run…).

- **Finance:** These rules are the product. "Never report a hit rate without baselines" is the anti-black-box thesis in one sentence; removing it removes the reason the product exists. Even if the numeric engine's daily verdict is demoted (Note 2), *every rule still binds the LLM chain's record*. The baseline rule does not die with the engine — always-UP and persistence cost nothing and are the honest yardsticks.
- **AI/Eng:** Cost check: none of the six rules costs meaningful engineering time. "Report, never assert" actively *saves* time (no test churn on honest negatives). There is no efficiency to harvest here.
- **Biz:** Regulatorily, these rules are what keep the product on the research side of the advice perimeter (fixed cadence, scenarios, transparent methodology). Weakening them increases legal exposure while decreasing differentiation. The one *addition* worth making (quant's rec): Brier score + calibration curve **above** the hit rate — more honest and meaningful at smaller samples.

**Decision:** Change nothing. Add Brier/calibration as the headline metric. The only "removal" consistent with the rules is removing *surfaces* (e.g., the constant numeric verdict), never the rules.

---

## Note 16 — §9.4 proved the data provider doesn't matter; evaluate

**Evidence.** Confirmed and correctly interpreted: four providers' fingerprints differ by 0.00005–0.00093 in distance while a regime change moves it 0.63–0.71 (~700×). Scope caveats: this holds for the **statistics/realism layer** (closes only). It does *not* cover: the taker buy/sell split (Binance-only; XGBoost feature — with the silent 1.0-fallback distortion found today), and obviously not news/sentiment.

- **Biz:** The commercial consequence is real and underused: the entire simulation product can run **key-free** (yfinance + ccxt_kraken), removing vendor risk and enabling cloud crons (Note 7). Put this in the B2B/methodology material — "provider-independent by measurement" is a credibility line.

**Decision:** Endorsed. Act on its consequences: key-free default order for the simulation path; keep Binance only for the XGBoost feature decision (Note 5).

---

## Note 17 — Part III §12: if θ is NOT MET, is calibration excluded? Do we show users a comparison of the two verdicts?

**Evidence (verified).**
- Yes — `fetch_latest_met_calibration` returns only MET rows (and since plan 012, excludes `source LIKE 'fake:%'`). With no valid MET row — the current, ongoing state — the forecast runs on the tuned **default θ** and records `theta_source="default-theta"` in the payload (auditable per-row).
- Comparison surfaces: **Home.py:85-94** prints the only true reconciliation ("Numeric engine … **agrees**/**differs** from the LLM verdict"); the **customer report** carries both runs and both track records; the dashboard/track-record pages let you *select* engines but don't compare; the weekly digest deliberately prefers the LLM chain. There is **no cross-engine agreement metric** anywhere — the quant reviewer's "free, unclaimed" statistic.

**Decision:** Mechanics work as designed and honestly. Gap: build the cross-engine agreement statistic (agreement rate; is agreement predictive of accuracy?) once the engine forecast has variance — it's free and unique. Until then Home's "differs" line reads as noise (see Note 2).

---

## Note 18 — Why must PopulationSimulationAgent and SimulationReportAgent make zero LLM calls? Why shouldn't the game theorist (or a persona agent) do the evaluating?

**Evidence.** The rule ("the math layer must be deterministic") applies **only to the two arithmetic layers**: pressure aggregation and the final weighted vote. The evaluating agents — MM, game theorist, scenario oracle, personalities — are all LLMs and *do* evaluate.

- **AI/Eng:** The distinction is **judgment vs arithmetic**. LLMs supply judgments (six decisions, a trap probability, a bias); deterministic code combines them. If an LLM did the combining, the verdict would not be reproducible from its inputs, could not be regression-tested, and the sentence "a language model may phrase the report, but it cannot bend the numbers" becomes false. Every property the product sells (auditability, reproducibility, the append-only record meaning something) hangs on this rule.
- **Finance:** This is also the standard control structure in any quant shop: models propose, deterministic aggregation disposes. A "persona agent" (Note 3) would slot in as another *input* — the rule doesn't prevent that; it prevents the persona from doing the weighting.

**Decision:** The rule is correct and load-bearing; the confusion dissolves once "evaluate" (LLM, allowed) and "aggregate" (deterministic, required) are separated.

---

## Note 19 — Herding measured twice: is it right? Is there scientific backing? How to verify?

**Evidence.** Formulas verified at core/analytics/stylized_facts.py:175-190 (|D−S|/N and (D−S)/N, None when N≤0); inputs are the **6 archetype decisions** (headcount) and market_impact sums (capital). The DB proves the quantization: only 0, ±0.1667, ±0.3333 ever appear for headcount. There is no capital-weighted *intensity*, only direction.

- **Finance — scientific anchors:** the intensity form descends from the project's anchor paper; the closest canonical academic measures are **Lakonishok–Shleifer–Vishny (1992)** (the LSV herding measure — buys/(buys+sells) against an expected proportion, with an adjustment factor) and **Sias (2004)**; Cont–Bouchaud (2000) for herding→fat-tails theory; Kirman (1993) for the mechanism. The *directional* variant is the project's own contribution — fine, but say so (the report does).
- **AI/Eng — is it valid?** At N=6 it is **archetype-agreement**, not crowd herding — the code's own caveat, now visible in the data (five distinct possible values). It isn't *wrong*; it's coarse. Three verification routes, cheapest first: (1) compare against the engine's own herding series (384 agents, continuous, same formula on capital flows — population_engine.py:346-347) — the internal consistency check; (2) compare against market proxies with known herd content: funding rates, long/short account ratio, ETF flow days; (3) the LSV measure computed on the engine's agent-level actions — a direct bridge to the academic literature.
- **Also in this note — the weighted vote** (0.40/0.35/0.25 short; 0.25/0.20/0.55 medium; the confidence formula): these weights are hand-set and unvalidated. Nothing wrong at this sample size, but once ≥60 scored days exist they are learnable (logistic regression of hits on components) — that, not baseline-boosting, is the principled version of Note 24's "feed the system" idea.

**Decision:** Formulas are sound and honestly caveated. Label headcount herding as archetype-agreement on all surfaces; verify via the engine's continuous herding + LSV on agent actions; revisit vote weights only after the sample supports it.

---

## Note 20 — Fraction-vectors vs 384 agent-level arrays: is the argument right? Should this design remain?

**Evidence.** The argument (fraction flow collapses Pareto capital → a lone whale's flip averages into smooth drift → returns go Gaussian → realism fails by construction) is **correct** — standard heavy-tail reasoning (the sum's tail is driven by its largest summand) and consistent with the cited literature (Bak, Lux–Marchesi-class models need heterogeneous shock sizes). Code confirms per-agent multinomial transitions and Pareto-within-cohort capital, rescaled so archetype totals equal the capital-share genes exactly.

- **AI/Eng:** Keep the agent-level design. And note carefully: the engine's *forecast blandness* (NEUTRAL every day) is **not** evidence against this design — it comes from the symmetric default θ + the ±1% band + 92% hold fraction. The realism result (fat tails MET) is evidence the agent-level choice did its job. The reversibility note in plan 006 (cohort size 1 recovers fractions) means nothing is locked in.

**Decision:** The reasoning is right; the design stays.

---

## Note 21 — Are the generated matrices / 14 base constants realistic? Will the results actually serve us?

**Evidence.** The 14 `BASE_*` constants are hand-written priors; the template×traits design keeps all behavioral variation attributable to ~29 genes + 4 traits ("archetypes differ in propensities, not topology") — verified in code (population_engine.py:72-187).

- **AI/Eng:** The *structure* is defensible engineering (216 free entries would be uncalibratable; the report is right). The *values* are uncalibrated priors, and the evidence says the whole assembly is not yet realistic in magnitude: kurtosis 0.86 vs 6.8, acf_return_1 +0.41 vs ~0, acf_abs_1 overshoot. The GA was supposed to calibrate the values and failed its first (only) real attempt. So: the results serve the **realism research program**; they should not yet drive any decision a customer sees (which, per Note 2, they effectively don't — NEUTRAL every day).
- **Finance:** "Take the DB results and make the final decision with the numeric engine" — not yet. The engine earns decision authority when (a) acf_return_1 is fixed, (b) a calibration passes the walk-forward gate or bounds become data-defensible, (c) its forecast shows variance and accrues ≥30 scored days. Until then it is a laboratory, and the LLM chain remains the decision layer.

**Decision:** Structure kept; treat values as provisional; the engine gets no decision authority until the three conditions above are met.

---

## Note 22 — The 16.8 realism story; recommendation: fix acf_return_1 before new features

**Evidence.** Your summary of §16.8 is accurate (lever probe, lag-20 limit-cycle diagnosis, slow-regime recipe, MET on 4 seed bases, three honest gaps).

**Decision:** Fully endorsed — this is the panel's consensus too (ABM expert #1, quant, and §44.3: "the most serious gap"). Mechanistically, the fix and the price-formation upgrade (Note 11) are the same work item: the trend-feedback that produces clustering also produces spurious momentum; separating them is the research task. Possible levers already in the design: decouple `trend_beta` from direction (let trend raise *activity* not *directional* transition mass), add a mean-reverting fundamentalist demand term (Chiarella/Farmer–Joshi form), or noise-trader demand independent of the trend. Any of these is a versioned engine change — cheap to iterate at $0 with the existing realism CLI.

---

## Note 23 — GA findings and the seven-point fix list; check current DB state

**Evidence.** DB today: **two calibration rows total** — `binance / NOT MET / 07-25 / best_fitness 0.4583` and `fake:default / MET / 07-25`. Nothing since. So the entire fix list is untested, and the "GA keeps failing" impression rests on **one real run** (see Note 26).

Assessment of the seven fixes:

| Fix | Verdict |
|---|---|
| λ‖θ−θ_default‖² regularization | ✅ Correct and cheap — directly addresses 29/29 genes moving |
| Rolling multi-window validation | ✅ Correct — single 488/150 split is fragile |
| Composition bounds (whale ≤ 5-10%) | ✅ Best done with on-chain data (Notes 12/15) — kills the absurd-composition mode structurally |
| acf_return_1 small weight (0.10) in fitness | 🟡 Right idea, one caution: with the current mechanism it *conflicts* with kurtosis (same lever generates both), so the GA may just kill clustering to satisfy it. Pair with the mechanism fix (Note 22) or use it as a **gate criterion** rather than a fitness term first |
| Identifiability sensitivity analysis | ✅ The single most valuable item — and the most publishable (5-seed θ scatter) |
| Per-N-generations OOS tracking (early stopping) | ✅ Cheap, standard, catches the divergence point |
| Data/parameter ratio (488 closes vs 29 genes) | ✅ Real: pre-freeze genes shown non-identifiable (from the scatter study) and dimensionality drops naturally |

- **AI/Eng — priority order:** (0) 5-seed verdict distribution *first* (the quant's point: one run is one draw; the pre/post-fix runs already disagreed), then (1) regularization + composition bounds, (2) rolling windows + early stopping, (3) acf_return_1 as gate. All $0 compute.

**Decision:** Adopt the list with the reordering above; the 5-seed study precedes everything because it tells you which genes to freeze — shrinking the problem before re-searching it.

---

## Note 24 — Two engines per day: a problem? And should baselines be strengthened (retrain XGBoost, RL-style co-evolution)?

**Evidence (verified).** Two rows per day, distinct `engine_version`, fully segmented by the evaluator — by design, not a bug; the daily_run guards prevent the $0 row from masking the paid run. Confirmed in the DB (2 rows/day since 08-01).

On strengthening baselines:

- **Finance:** There is a category error to avoid. A **baseline** exists to be a *stable, simple, honest* yardstick — always-UP and persistence derive their value from being frozen and dumb. If you continuously strengthen a baseline to "feed" the system RL-style, you destroy the interpretability of the time series of comparisons (was the simulation worse this month, or did the opponent get better?) and you quietly convert the honesty apparatus into a modeling competition. GIPS-style comparability requires stable composites.
- **AI/Eng:** The legitimate versions of your instinct: (1) XGBoost *is* retrained daily already (fresh model each run, verified at trainer.py:35-90) — it is a live baseline, not stale; version its feature set if you change it. (2) The "adversarial improvement" idea done right = **learn the aggregation weights** from outcomes once ≥60 days exist (Note 19), and **use baseline-vs-simulation gaps as diagnostics** (which regimes does the sim lose in?). (3) If you want a stronger *challenger* model, add it as a **fourth, separate baseline** (e.g., a logistic model on the same features) rather than beefing up an existing one — additive, disclosed, comparable.
- **Bug flag (found today):** on `engine-numeric-*` rows `ml_prediction` is always "NEUTRAL" (snapshot built without `prediction=`, main.py:1313-1324), so the engine-track's XGBoost baseline is fake. Fix before ever quoting `evaluate --engine engine-numeric-v2` baselines.

**Decision:** Two engines/day: fine. Baselines: keep frozen-and-simple; add challengers as new baselines; learn vote weights from outcomes later; fix the NEUTRAL-echo bug.

---

## Note 25 — Newspaper vs the old sentiment flow: does sentiment still run? Was it useful?

**Evidence (verified).** Both run daily, in the same chain, before the simulation: `fetch_prices → fetch_news (Perplexity) → analyze_sentiments (OpenAI) → features → predict`, then the paper. Sentiments rows exist through 08-13 (real values, e.g. 08-13 overall −0.2). Uses: 5 of 10 XGBoost features + the nullable `SimulationContext.sentiment*` fields the agents read.

- **Finance — was it useful?** Partially measurable: sentiment features are in the XGBoost importance chart (Phase 1 artifact), and the null-sentiment honesty fix (phase3b-nullsent) implies days without it degrade context. But no ablation has ever been run (sentiment on/off vs hit rate) — unknowable at current sample size.
- **AI/Eng — the redundancy is real:** you now pay for two news channels daily (Perplexity news ≈ part of the $0.035 chain; the 6-source paper ≈ $0.06-0.10). Consolidation option: derive the five sentiment scores from the newspaper distillation call ($0 extra) and drop the separate Perplexity news + sentiment calls. Saves ~30-40% of the LLM chain cost and removes a duplicated information source — but it changes both XGBoost features and context inputs → **breaking change on both records**. Defer to the post-freeze batch (with Notes 3, 8).

**Decision:** Both flows are live; sentiment still feeds features + context. Plan the consolidation (newspaper-derived sentiment) as part of the single post-30-day breaking change.

---

## Note 26 — Still questioning the GA; "we never find MET after the first day"

**Evidence — an important correction.** The record shows: the **only MET ever was the fake smoke run** (synthetic closes, 0.38s of compute); the **single real run was NOT MET**; there have been **zero further calibrations** (2 rows total, both 07-25). "We keep failing to find MET" is actually "we ran it once, honestly failed, and never retried." The quoted report passages (the GA page launches nothing; in-sample the GA can only win; report-never-assert) are all consistent: the apparatus is honest, the sample is n=1.

- **Finance:** One NOT MET from one run is not evidence the GA is useless — it is evidence the gate works and the problem (29 params, 488 closes, no regularization, boundary-heavy warm start) was under-constrained. The expected value of the GA is now concentrated in the **identifiability paper**, not in producing a production θ.
- **Biz:** The NOT MET is literally the best marketing exhibit the project has ("we published our own failed calibration in red") — the report says this three times, and it's right. Deleting the GA deletes that story.

**Decision:** Same as Notes 2/23: GA stays as a research instrument; next action is the 5-seed study + regularized re-run with data-defensible bounds; no production role until a real MET passes the gate.

---

## Note 27 — Is the cost ceiling strangling the project? Should we raise the budget?

**Evidence.** Burn ≈ $3.5-4/month vs a $5 self-imposed ceiling; marginal browsing user $0; the report's own analysis (§51.3): "the only scarce resources are the developer's hours and the calendar."

- **Finance:** The constraint that is actually binding is **not money — it is calendar (30-day floor) and your hours**. Raising the budget does not buy back either. However, three specific spends *do* convert dollars into data/results and are currently blocked only by the ceiling: **ETHUSDT** (~$0.12/day → doubles accrual, makes the write-up cross-asset), the **3-LLM ablation** (~a day of runs), and the **fidelity experiment** (a few dozen chain runs). Total ≈ $8-12/month.
- **AI/Eng:** The discipline has demonstrably improved design quality (cache-first, distill-before-prompt, $0 paths everywhere). Keep the *policy* (confirm-gated spends, cost printed) and raise the *number*.
- **Biz:** Your instinct ("no point raising resources without tangible progress to fund") is right in general and wrong in the three cases above — each produces a concrete asset (bigger denominator, a publishable spread, a measured bias report card). Fund outcomes, not intensity.

**Decision:** Raise the ceiling to ~$10-15/month, earmarked exclusively for ETH + ablation + fidelity experiment. Keep every existing $0-path and confirm-gate rule.

---

## Note 28 — Herding from 6 decisions can't show fat tails; how do the layers relate; is our logic broken? (+ literature check)

**Evidence.** Confirmed: the 6-decision herding is quantized and cannot (and was never supposed to) produce fat tails — the code's own caveat says "archetype-level herding until the numeric engine supplies a real population. That gap is precisely why M2 exists."

- **AI/Eng — the logic is not broken; it is a two-level design with one missing bridge.** Level 1 (LLM chain) = *interpretive*: six representative minds produce reasons, scenarios, trap logic — information no numeric engine can produce. Level 2 (engine) = *statistical*: 384 agents produce the distributional properties no six minds can. This mirrors the literature's own convergence: FCLAgent (PRIMA 2025) is exactly this hybrid — LLM sets behavioral direction, rule-based numerics set price/volume — and the report calls it "the hybrid design pattern KZAI independently arrived at." MM/GT evaluating the N=6 herding is fine *as narrative input*, mislabeled if presented as crowd measurement (the professor's precision point: always say which gauge a number came from).
- **The real gap:** the two levels barely talk. Today the only bridge is the parameter mapper (LLM signals → θ tilt). The engine's continuous herding, state fractions, and distributional stats never flow back into the LLM chain's context, and MM/GT never see them. A principled, additive fix: inject a small nullable `engine_stats` block (capital-weighted herding, dominant state, p_up/p_down from the 64 replications) into `SimulationContext` so MM/GT reason over measured crowd dynamics instead of six-vote herding. Nullable + disclosed = additive, but it changes prompts → schedule with the post-freeze batch.
- **Finance:** "Should MM/GT stop evaluating because the engine will solve it" — no: the engine measures *how much* crowding; MM/GT interpret *who profits from it*. Those are different questions; you need both. What must not happen is the dashboard implying the ±0.1667 number is a crowd measurement.

**Decision:** Logic sound; label the gauges; build the engine→context bridge as the flagship post-freeze improvement.

---

## Note 29 — Are we on the right path, or lost in complexity?

**The synthesis, honestly:**

**What is genuinely right (rare, keep):** the honesty-by-architecture stack (append-only log, nullable stats, baselines, report-never-assert, versioned records) — the reproducibility audit context says 0/19 published LLM-trading studies are fully reproducible; this project would beat 17 of 19. The capital-vs-headcount insight and its bug-fix story. The two-level design (Note 28). The cost discipline. The weekly cadence that caught the fake-θ incident within days. None of this is "lost."

**Where the drift risk is real:** (1) the numeric engine's *daily verdict* shipped before the engine earned decision authority — a constant NEUTRAL line now sits on the flagship page (Note 2); (2) three version bumps in five days — the credibility clock is the scarcest asset and it keeps restarting (Note 4); (3) research energy has gone into breadth (newspaper, weekly PDF, playground) while the two deepest scientific issues (acf_return_1, identifiability) sit open — and they are the publishable ones; (4) 08-04 proved the cron can still die silently *after* the retry fix.

**The path forward, ordered:**
1. **Freeze** the phase3c-newspaper contract until ≥30 scored days (~mid-September given the restart). Every idea in these notes that touches prompts/context goes into one batched post-freeze bump (chain memory, engine→context bridge, sentiment consolidation, per-theme scores).
2. **Protect the clock**: dead-man's-switch alert this week (08-04 is the proof it's needed); optionally the GH Actions migration with key-free providers.
3. **Cheap product wins** (no version bump): delta line, metric explainers, waitlist, divergence-day surfacing, cross-engine agreement stat (once the engine varies).
4. **Research track** (all $0): 5-seed GA identifiability study → regularized re-run with on-chain-grounded bounds → acf_return_1/price-formation work. This is the paper.
5. **Demote, don't delete**: engine + GA move from "daily product" to "credibility & research layer." XGBoost stays as a frozen baseline. All six epistemic rules stay.
6. **Spend a little more**: raise the ceiling to ~$10-15 for ETH + 3-LLM ablation + fidelity experiment — the three purchases that grow the dataset and the publishable results.

**Bottom line:** The project is not lost — it has built the hardest, rarest part (a falsifiable, honest measurement apparatus) and is now at the classic fork where the temptation is to add capability. The notes' instinct to *simplify the product surface* is right; the instinct to *delete the scientific machinery* would be wrong. Narrow the surface, freeze the contract, let the calendar accrue the one asset nobody can copy — the forward-only record — and put the research hours into the two questions that are papers, not features.

---

*Prepared 2026-08-13. Evidence: KZAI Complete Project Report v2 (126 pp), live code (file:line cited), live Supabase (queried same day). No code or docs were modified.*
