# The personas are if-statements: what it would take for each person to decide

**Date:** 2026-10-01 · **Status:** research note and proposal. No code changed, nothing agreed yet.
If the owner adopts a direction from §6, it becomes `plans/019-*.md`.
**Question from the owner:** persona behaviour looks mostly deterministic. Each person
does not seem to decide from their own personality or experience. Is that true, and how
should the persona agents be designed instead?

**Short answer:** yes, and it is stronger than "mostly". On every stored day, every
persona decision equals the output of a ~60-line Python rule set transcribed from the
prompts. The language model chooses no trade and decides nothing. It only does the
arithmetic the prompt spells out and writes a sentence about it. The
[2026-09-18 heterogeneity note](2026-09-18-crowd-heterogeneity.md) and plan 018 dealt with
*unanimity*. They could not deal with *agency*, and agency is what this note is about.

---

## 1. The measurement: a shadow evaluator against the stored record

I transcribed every trigger in `ai/prompts/simulation/persona_prompts.py` as a plain
Python predicate, using the version in force for each run. The FOMO v1 rules apply before
2026-09-30 20:13 UTC and the plan 018 rules after it; the other five archetypes have not
changed since 2026-09-17. I evaluated those predicates on the exact inputs each person saw:
`market` and `sentiment` from `crowd_runs.payload`, the wallet from
`persona_days.state_before`, `me` from `personas.traits`, and retail chatter rebuilt from
the previous run's orders. Four conditions need the model to read text: the cautious
"concrete alarm" in `my_pages`, panic `headline_shock` ("my_pages contains an ALARMING
item"), and the retail-chatter wording in whale `fade_retail` and the FOMO chase. For
those four, the rule was evaluated both ways, and a model answer that matches either way
counts as consistent.

Data: production `btc-v1`, 2026-09-17 → 09-30, 17 runs, 612 persona-days, 1 fallback.

| | Result |
| :-- | :-- |
| Decisions where the model's **action** equals the rule's | **611 / 611 (100%)** |
| Decisions where the model's **trigger and action** equal the rule's | **611 / 611 (100%)** |
| ...for gpt-5-mini / gpt-5-nano / gpt-oss-120b / gpt-oss-20b | 100% / 100% / 100% / 100% |
| Persona-days where reading text *could* change the answer | 27 (4.4%): 26 panic `headline_shock`, 1 whale `fade_retail` |
| ...where the model used that freedom to act | 2 |
| Cohort-days (n > 1) unanimous in action | 66 / 70 (94%) |

The four non-unanimous cohort-days were all explained by something other than personality:

| Day | Split | Cause |
| :-- | :-- | :-- |
| 09-21 speculator | 3 BUY `breakout`, 2 SELL `take_profit` | wallet: the two sellers held positions up > 8% |
| 09-22 speculator | 3 HOLD, 2 SELL `take_profit` | wallet, same rule |
| 09-28 FOMO (replay) | 8 HOLD, 1 SELL `take_profit` | plan 018 threshold: FOMO-01's own 4.74% |
| 09-28 panic (replay) | 2 HOLD, 1 SELL `headline_shock` | **the only text judgement that traded.** The same model on the same paper held in the live run |

**What the model contributes beyond the rule:**

- **Size: copied from the worked example.** `risk_alarm_trim` sized 15% in 33/33 cases,
  `overbought_trim` 20% in 7/7 and `distribute_into_euphoria` 10% in 2/2, each the number
  in the prompt's example. `momentum_chase` was 75 (the example), 80, 70, or 20 (the
  cooling-off cap).
- **Confidence: not used anywhere.** The ledger, the aggregation and the verdict never
  read it. Only `app/queries.py` displays it.
- **Journal: a paraphrase of the trigger's numbers.** Every cautious journal on 09-18
  cites "fed −0.65 and volatility 6.38" and "trim 15%". Of 611 journals, 16% share any
  content word with the person's backstory, and those shared words are archetype
  vocabulary ("thesis", "ambiguity", "cautious"), not biography. Word overlap between
  journals in the same cohort is 0.19 on the same day and 0.17 across different days. They
  read like one template.
- **The newspaper changed one trade in 611.** The multi-source paper (6/6 sections on 12
  of 14 days, ~2.8k chars) is the product's main input, and it has almost no effect on
  any decision.

**The verdict without the model:** I recomputed every run with zero LLM calls, using the
rule's trigger and the midpoint of the prompt's size range. **15 of 17 verdicts are
identical.** The two that differ, 09-21 (bearish → neutral) and 09-28 replay
(bearish → neutral), are exactly the two decisions where the model read text: WHALE-01
fading "nine of nine FOMO traders bought" (−1.47% of crowd equity) and PANIC-02's
geopolitical `headline_shock` (−0.23%).

Persona calls over the record cost $0.44 (~2.3k tokens in, ~500 out per call). The
money is not the problem. The claim the product makes is: "36 named personas read
their own slice of the paper, each returns one order". As built, it is not true in
substance.

## 2. Why: the prompt asks the model to be a rule engine

This was a deliberate trade, not an accident. Plan 015 fixed real failures: models named
the wrong trigger, chased on conflict days, and invented numbers. It fixed them by making
the decision mechanical:

> Act ONLY on a trigger listed below. Check them in the order written; the FIRST trigger
> whose conditions are ALL true wins. Verify every numeric condition against the input.

Each trigger is a numeric predicate over `market`, `sentiment` and `wallet`. Of the 22
triggers, 4 contain a text condition. On these 14 days the cautious one never mattered:
whenever volatility was above 4, the sentiment arm (`fed` or `politics` < −0.3) had already fired. Nothing in the backstory, the pages, the journal,
the mood or the model family can enter a predicate, so none of it can change a decision.
The model is asked to evaluate a decision table, and it does so faithfully, so the result
is one decision table per archetype.

Plan 018 and Layer A of the 09-18 note replace the shared thresholds with per-person
numbers (`me.chase_sentiment`, …). That breaks **unanimity**, because 36 different
if-statements are no longer 6. It cannot create **agency**, because a decision that Python
reproduces exactly is, by definition, not the model's. These are two different goals, and
the design needs to choose deliberately between them:

| Goal | Needs an LLM per person? | How |
| :-- | :-- | :-- |
| **Heterogeneity**: 36 people behave differently | No | thresholds, wallets, attention, networks (classic ABM; Granovetter 1978) |
| **Agency**: the decision comes from the person's reading, character and history | Yes, and this is the only thing that justifies one | the model must own a decision that the rules do not already fill |

The literature is consistent on this point. Prompting a persona has a modest effect when
the persona's variables carry little explanatory power (Hu & Collier, ACL 2024). LLM
populations collapse to the modal answer unless they differ *structurally*: different
information, histories and numbers (the sources cited in the 09-18 note §3). Our design
removed every structural difference from the decision path and then handed the models
the mode as a worked example.

## 3. What a person is in the systems that work

- **TwinMarket** (Yang et al., NeurIPS 2025) gives each LLM investor a
  **Belief–Desire–Intention** loop: it reads posts and news, updates its *beliefs*,
  forms an *intention* and trades. Profiles come from real investor data, and agents
  influence each other through a social feed. The result reproduces fat tails,
  volatility clustering and self-fulfilling prophecies at up to 1,000 agents. The
  decision is the agent's own; the market mechanics are rules.
- **Generative Agents** (Park et al., UIST 2023) and **FinMem** (Yu et al., ICLR 2024
  workshop / AAAI-SS) make *memory* the carrier of identity: a memory stream with
  periodic **reflection** that turns experiences into beliefs, and layered memory with
  different decay rates. Today our only memory is the last five journal lines, and no
  trigger reads them.
- **Behavioural finance on experience.** Malmendier & Nagel (QJE 2011): people who
  lived through low returns take less risk for decades, and recent experience weighs
  more. Kaustia & Knüpfer (JF 2008): investors over-weight their own past outcomes.
  The disposition effect (Shefrin & Statman 1985; Odean 1998) and attention-driven
  trading (Barber & Odean 2008) are person-level and measured. "Own experience" is a
  documented driver of individual decisions, not decoration.

The common pattern: **rules for mechanics and guardrails, the model for interpretation,
memory for identity.** In practice, our design does the reverse: the rules interpret, and
the model does the mechanics.

## 4. Proposal: reflexes in code, judgement in the model, memory from the ledger

Everything below keeps the invariants: `core/crowd/` stays pure, the ledger is the only
source of money, the verdict is `verdict_from_flow` over ledgered orders, a failed call
is a flagged HOLD, statistics stay nullable, prompts live in `ai/prompts/`.

### 4.1 Reflexes and standing orders: deterministic, honest, free (`core/crowd/`)

The parts of today's triggers that *should* be mechanical become arithmetic that runs
without a model. These are the risk exits real people automate: stop-loss at the person's
own loss tolerance (`stop_out`, `capitulation`, `drawdown_flinch`) and the speculator's
take-profit.

- They become **standing orders** the ledger checks at the close, before any call:
  "sell X% if close < stop". Defaults come from the person's traits (Layer A ranges).
- **The model can set or move its own standing orders** in its answer ("tighten my stop
  to 76,000", "take profit at 90,000"). The person plans (BDI's *intention*), and the
  ledger executes. Execution stays audit-proof and the plan is personal.
- When a reflex fires, the person is told what happened that day and still decides about
  the rest.

This keeps the gain from plan 015, where a stop always fires, and it is honest: the
record says the reflex fired, not that a model chose it.

### 4.2 The discretionary decision: the model's actual job

The trigger checklist is replaced by a person and a structured judgement:

- **Input:** a per-person **persona card** (§4.3), the archetype's *tendencies* in prose
  ("you hate missing a move", "ambiguity makes you sit still") as soft priors rather than
  predicates, the hard caps, today's pages, market, wallet, own experience (§4.4) and
  social feed.
- **Output** (BDI-shaped, validated by code):
  - `noticed`: 1–3 items, each `{source: "my_pages.<section>" | "market.<field>" |
    "wallet.<field>" | "social" | "my_experience", quote_or_value}`. **Grounding check:**
    the section must exist in this person's `my_pages` and the quote must be found in it,
    or the field must exist and the value must match. Stored as `grounding_ok`. This
    replaces "name a trigger" with "cite your evidence" and keeps "never invent a number".
  - `read`: how *I* read today, given my beliefs (bullish / bearish / unclear for me),
    in one line.
  - `action` BUY / SELL / HOLD and **`conviction`: light / normal / heavy**. The ledger
    maps conviction to the person's own size range (a trait). The model never writes a
    size, so there is no example number to copy.
  - `standing_orders` (optional) and `journal`.
- **No numeric worked examples.** If examples stay, there should be one per archetype,
  showing the output *format*, with two members of the same archetype reading the same
  input differently.

### 4.3 The persona card: a person, not a template line

Today a backstory is one of 9 rotated template lines that no rule reads. Instead, each
person gets a card drawn from archetype-conditional distributions and stored in
`personas.traits`:

- **Formative experience**, e.g. "first coins bought at the 2021 top, sold at −60% in
  2022", "entered with the 2024 ETF rally, has never seen a bear market", "lost money in
  the FTX collapse". Malmendier & Nagel make this the best-supported source of
  person-to-person difference.
- **Beliefs:** what moves BTC in this person's view (Fed, adoption, flows, influencers),
  and which paper sections they trust or dismiss.
- **Goal and horizon:** retirement pot, quick money, treasury.
- **Disposition:** loss aversion, attention to the screen, whether they hold losers and
  sell winners.

The card is what makes CAUT-04 and CAUT-09 different readers of the same regulatory
column. Two cautious people can disagree about whether an enforcement headline matters,
which is exactly the judgement the current design takes away.

### 4.4 Experience: memory the ledger computes, beliefs the person writes

- **Ledger-derived experience (pure, `core/crowd/`)** gives facts and never lets the
  model invent a past. Examples: my last N trades and where price was 5 days later;
  P&L versus simply holding since day one; "3 times I sold on a red day; price was
  higher 5 days later in all 3". Each person's history differs because their trades
  differ.
- **Weekly reflection:** one call per person per week. From those facts and the
  journal, the person rewrites 1–3 "beliefs I hold now" lines. They are stored
  append-only and read back daily (Generative Agents' reflection, FinMem's deep memory).
  This is learning that is visible in the record: a cautious person shaken out twice may
  write "trimming on Fed fear cost me; I wait for price to confirm". Personalities differ
  in *how* they learn. The panic seller remembers the pain, not the lesson. Beliefs
  never change caps or archetype.

### 4.5 Structural diversity: still needed, still cheap

These items from the 09-18 note Layer B still apply. **Attention:** not everyone looks
every day (Barber & Odean). The probability rises with big moves and open positions, and
it cuts calls. **A personal follow network** replaces the census chatter. **Layer A
thresholds** move into the reflexes in §4.1.

### 4.6 What moves where

| Concern | Today | Proposed |
| :-- | :-- | :-- |
| Stop-loss / risk exits | model evaluates a predicate | ledger standing order (pure) |
| Whether to trade today | model evaluates a predicate | model's judgement |
| How much | model copies the example | ledger maps conviction to the person's own range |
| Why | trigger name | grounded `noticed` items + `read` |
| Personality | one template line no rule reads | persona card, read by the judgement |
| Experience | last 5 journal lines | ledger-derived facts + weekly beliefs |
| Verdict / book / payoff | pure | pure (unchanged) |

## 5. Risks, and how each one is measured instead of argued

| Risk | Mitigation | Metric |
| :-- | :-- | :-- |
| The model reads wrong or invents (why plan 015 went mechanical) | grounding check; reflexes stay mechanical | `grounding_ok` rate |
| Noise passes for personality | resample each input k = 3 times | **test–retest** action agreement per person |
| Hivemind / mode collapse returns | cards, memories and pages differ; conviction labels; no numeric examples | within-cohort dispersion, and **between-person > within-person variance** (ICC) |
| Personality text does nothing | causal test: swap two same-cohort cards, keep the wallets | share of decisions that follow the card |
| The paper still does nothing | ablation: replay with `my_pages = null` | share of decisions that change (today ≈ 1/611) |
| Archetypes blur | soft priors plus caps | cohort ordering holds: FOMO buys up-days more than cautious; panic sells red days more than methodical |
| Replays stop being bit-identical | already the case (PANIC-02, 09-28). Store raw output, compare distributions | replay agreement rate |

The last row is a real cost, and it has to be accepted knowingly: once the model decides,
a replay is a re-sample. That is also what "a person decided" means. The record stays
auditable through `input_hash`, the stored `noticed` evidence and the stored raw answer.

## 6. Recommendation and staging

0. **Make the problem visible (no behaviour change).** Land the shadow evaluator as a
   per-run metric: the share of decisions reproducible by the rule set, today 100%.
   Disclose it beside the head count. It becomes the regression test for everything
   below.
1. **Pilot one archetype: cautious_investor.** It is the largest cohort (11), the most
   collapsed (`risk_alarm_trim` 15%, 33/33), and the archetype whose decision is supposed
   to be about reading the regulatory and macro columns. Its stop moves to a reflex. It
   gets cards, conviction→size, grounding and ledger-derived experience. Replay
   09-17 → 09-30 on the stored papers (no hindsight) against the current prompt, with
   k = 3 resamples and the ablations in §5. Cost: 14 days × 11 people × 3 ≈ 460 calls,
   under $1.
   **Adopt if:** rule-reproducibility drops well below 100%, test–retest stays ≥ ~80%,
   between-person variance exceeds within-person variance, the paper and card ablations
   move a material share of decisions, and the cohort still trims on alarm days more
   often than it buys.
2. **Roll out to the other five archetypes**, with reflexes and Layer A thresholds for
   each.
3. **Weekly reflection, attention and the follow network**, measured the same way.

If the owner instead wants the decisions to stay fully reproducible, the honest
alternative is to **drop the per-person model call**, run the triggers as arithmetic in
`core/crowd/` (Layer A gives the heterogeneity), keep the LLM for the analyst note only,
and stop describing the personas as reading the paper. Paying for 36 calls whose answers
a Python function reproduces exactly is the one option this evidence rules out.

## Sources

- [TwinMarket: A Scalable Behavioral and Social Simulation for Financial Markets (Yang et al., 2025)](https://arxiv.org/abs/2502.01506) · [code](https://github.com/TobyYang7/TwinMarket)
- [Quantifying the Persona Effect in LLM Simulations (Hu & Collier, ACL 2024)](https://aclanthology.org/2024.acl-long.554/)
- [FinMem: layered memory and character design (Yu et al.)](https://arxiv.org/abs/2311.13743)
- Park et al., *Generative Agents: Interactive Simulacra of Human Behavior*, UIST 2023 (memory stream, reflection, planning)
- [Malmendier & Nagel, Depression Babies, QJE 126(1) 2011](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1369049)
- Kaustia & Knüpfer, *Do Investors Overweight Personal Experience? Evidence from IPO Subscriptions*, JF 2008
- Shefrin & Statman 1985; Odean 1998 (disposition effect); Barber & Odean 2008 (attention); Granovetter 1978 (thresholds)
- Earlier sources on persona collapse and market ecology: [2026-09-18 heterogeneity note §3](2026-09-18-crowd-heterogeneity.md)

*For informational purposes only. Not financial advice.*
