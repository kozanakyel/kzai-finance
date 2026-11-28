// KZAI post-mortem paper — compile with:  typst compile main.typ
// Two-column arXiv-style layout, Typst 0.15.

#set page(
  paper: "a4",
  margin: (x: 1.7cm, top: 2.2cm, bottom: 2.4cm),
  columns: 2,
  numbering: "1",
)
#set columns(gutter: 22pt)
#set text(font: "New Computer Modern", size: 9pt)
#set par(justify: true, leading: 0.6em)
#set heading(numbering: "1.1")
#show heading: it => block(above: 1.1em, below: 0.65em, text(size: 9.5pt, it))
#show figure.caption: it => text(size: 8pt, it)
#show link: set text(fill: rgb("#1c5cab"))

#let affil(body) = text(size: 8.5pt, style: "italic", body)

// ---------------------------------------------------------------- title block
#place(top + center, scope: "parent", float: true, clearance: 1.6em)[
  #text(size: 15.5pt, weight: "bold")[
    When Six Agents Always Have an Opinion:\ an Honest Negative Result from an
    LLM-Based Behavioral Market Simulation
  ]
  #v(0.9em)
  #text(size: 10pt)[Uğur Akyel]
  #h(0.6em) #affil[KZAI Finance — independent research]
  #v(0.3em)
  #text(size: 8.5pt, fill: rgb("#52514e"))[KZAI v1 post-mortem · report v1.0 · August 15, 2026 · observation window 2026-07-13 → 2026-08-13]
  #v(0.5em)
  #block(width: 82%)[
    #set par(justify: true)
    #set text(size: 8.5pt)
    #align(left)[
      *Abstract* — We built a daily behavioral market simulation for Bitcoin: six
      capital-weighted LLM investor archetypes, an adversarial market-maker agent,
      and a game-theorist agent, all reasoning over a curated six-source daily
      newspaper, aggregated into a directional verdict and persisted append-only
      before outcomes existed. After a 31-run observation window we audited every
      stored verdict against realized closes. The result is unambiguously
      negative: 23.3% directional accuracy at one day versus 56.7% for an
      always-NEUTRAL baseline; none of 21 signal-to-forward-return correlations
      significant; confidence *anti*-calibrated (0 of 16 calls with stated
      confidence above 0.2 were correct); and two of six archetypes — including
      the one carrying 35% of the capital weight — behaving as constants. We
      describe the architecture, the measurement apparatus that made the failure
      measurable in 25 days rather than after years of narrative, the structural
      diagnosis (LLM agents always produce an opinion, so aggregation manufactures
      conviction from a flat tape), what we removed in response, and seven
      transferable lessons. We argue the honestly instrumented negative result is
      the actual contribution: the apparatus that falsified the product's central
      claim is the only component that unambiguously worked.
    ]
  ]
]

= Introduction

The project's founding bet was not "predict the market." It was: *simulate the
people in it*. If six heterogeneous investor archetypes — a FOMO trader, a
methodical accumulator, a whale, a cautious allocator, a speculator, a panic
seller — read the same day's information through different lenses, their
aggregate behavior might carry information that no single indicator does. The
product thesis wrapped around this was explicitly anti-black-box: publish every
daily verdict *before* the outcome exists, score it against honest baselines,
and let the track record speak.

This paper reports what happened when we did exactly that. The short version:
the track record spoke, and what it said was *no*. Between 2026-07-13 and
2026-08-13 the system produced 31 stored runs; an outside-style audit of those
runs#footnote[_Reality Audit — what the stored verdicts actually did against
real BTC_, project archive `docs/notes/2026-08-14-reality-audit.md`. All
scored-window numbers in this paper are drawn from it.] found no predictive value in the headline verdict, no information
in any continuous behavioral aggregate, an inverted confidence signal, and a
structural bug that had silently frozen the largest capital weight in the
population for the project's entire history.

We publish this as a negative result for two reasons. First, the
instrumentation was built *before* the claims, so the failure is measured, not
anecdotal — every number below comes from verdicts persisted append-only ahead
of their outcomes, with no backfill path. Second, the diagnosis is structural
rather than statistical: it names a failure mode — *LLM ensembles manufacture
conviction* — that any team aggregating "what would you do?" answers from
language models will meet.

= The system under test

== Input layer: the daily newspaper

Each morning a query-generator LLM produces six themed queries (macroeconomic,
regulatory, market analysis, geopolitical, technical, social pulse), each routed
1:1 to a different search backend (Tavily, Groq Compound, OpenAI Web, Perplexity
Sonar, xAI Web, xAI X-Search). A distillation call compresses the six result
sets into nullable themed sections stored per day — the *newspaper*. Three rules
keep it honest: papers are created forward-only (a backdated search would leak
hindsight), cache-first (a retry re-reads instead of re-paying), and the paper
is enrichment, never a dependency (a missing paper produces a disclosed warning,
not a crash).

== Simulation chain: nine LLM calls

A scenario oracle drafts 3–5 scenarios from the full context (price history,
RSI, five sentiment scores, the newspaper). Six personality agents then act in
parallel — each seeing *only its own newspaper sections* (the FOMO trader reads
social pulse; the whale reads macro and regulatory), a differential-information
design intended to produce genuine heterogeneity. A zero-LLM aggregation step
computes buy/sell/hold pressures and herding gauges, weighting each agent by
$"market_impact" = "capital_share" times "confidence"$. A market-maker agent
names the crowded side and a liquidity-hunt zone; a game-theorist agent labels
the day's trap (bull trap / bear trap / none, with a probability); a
deterministic report step folds everything into a weighted vote: short-term and
medium-term bias, a confidence score, and an invalidation condition. One row per
day, append-only, \$0.12 per day all-in.

== The siblings that rode along

Three further components existed during the window and matter to the audit: an
XGBoost one-day classifier retained purely as a *baseline*; a pure-numpy
population engine (384 agents) that had passed a stylized-facts realism gate
(fat tails, volatility clustering) and emitted its own daily forecast; and a
genetic-algorithm calibrator with a walk-forward holdout gate, whose one full
run honestly reported NOT MET on its own fitness criterion.

= The measurement apparatus

The one design decision that made this paper possible predates every claim:
*build the scoreboard first.*

- *Append-only runs.* A verdict, once written, is never updated. Re-running a
  day adds a second visible row; it cannot overwrite the first.
- *No backfill.* The pipeline refuses to research a past date, because a search
  executed today about last Tuesday returns articles written after last Tuesday.
  The absence of a backfill path is what makes every stored verdict provably
  hindsight-free.
- *Nullable honesty.* Missing inputs become disclosed warnings on the run
  record, not silent defaults.
- *Baselines always printed.* Every evaluation renders the same table for
  always-UP, always-NEUTRAL, persistence, and XGBoost — the laziest possible
  competitors — next to the simulation.

The audit below required no special tooling: it is a straight join of stored
verdicts against the `prices` table. It was completed in an afternoon, on the
project's own data, with no possibility of hindsight leakage. We believe most
commercial systems in this category structurally cannot be audited this way,
and we consider that fact — not any model output — the project's real asset.

= The observation window

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig1_market.svg", width: 100%),
  caption: [The market being predicted: BTCUSDT daily closes (top) and daily
    returns (bottom) over the audit window, from the project's own `prices`
    table. Blue/red bars close outside the ±1% band (up/down); gray bars close
    inside it. The realized regime mix was 6 UP / 19 NEUTRAL / 7 DOWN — a
    range-bound month in which "say NEUTRAL every day" was the strategy to
    beat.],
) <fig-market>

@fig-market shows the tape. The window was dead flat: total move
#text[+0.62%] over the month, daily $sigma approx 1.34%$, and 19 of 32 days
closing inside the project's own ±1% scoring band. This cuts both ways. It is
the hardest regime for a directional system, *and* it sets a brutally high
lazy-baseline bar: always-NEUTRAL scores #text[≈57%] here. Any claim of skill
had to clear that, not 33%.

= Results

== Directional accuracy

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig2_hitrates.svg", width: 100%),
  caption: [Directional hit rate of the simulation (blue) against the four
    baselines (gray), at both horizons, over the audit window. The simulation
    finishes below every baseline except always-UP at one day — and below all
    of them at seven days.],
) <fig-hitrates>

The headline result (@fig-hitrates): the simulation's short-term bias was
correct on *7 of 30 days (23.3%)*, versus 56.7% for always-NEUTRAL, 36.7% for
the XGBoost baseline, and 33.3% for persistence. Under a random-1/3 null,
$p(gt.eq 7 "hits") = 0.92$ — the observed record is *worse* than guessing. At
the seven-day horizon it is 16.7% against a best baseline of 37.5%. Splitting
by prompt version does not save it: the newspaper-enriched version scores
higher in absolute terms only because its sub-window was 75% neutral; against
its own contemporaneous baselines it still finishes last.

The mechanism is visible in the predicted-vs-realized mix: the system issued 16
directional calls in a month where only 13 days moved beyond ±1%, and
distributed them nearly independently of what happened.

== The continuous signals carry nothing

Pearson correlations of every stored behavioral aggregate against forward
returns at 1/3/7-day horizons — 21 tests — produced *no significant
relationship* (@fig-correlations). The best p-value, 0.092, is almost exactly
the expected minimum across 21 pure-noise tests ($approx 0.05$). Worse than
uninformative: `weighted_capital_flow` and both herding gauges carry the
*wrong sign* — more measured buying pressure preceded slightly *lower* forward
returns. The buy-pressure and herding machinery — the conceptual core of the
product — had no measurable relationship with what the market subsequently did.

#figure(
  image("figures/fig4_correlations.svg", width: 100%),
  caption: [Pearson $r$ of each stored behavioral signal against forward
    returns at 1 day (filled) and 7 days (open). Nothing is significant
    (best $p = 0.092$ across 21 tests); capital flow and herding direction sit
    on the wrong side of zero.],
) <fig-correlations>

== Confidence is anti-calibrated

#figure(
  image("figures/fig3_calibration.svg", width: 100%),
  caption: [Directional accuracy by stated confidence bucket. Accuracy is
    nonzero only where the system was *unsure*. If true accuracy were even
    33%, $p(0"/"16) approx 0.0015$.],
) <fig-calibration>

@fig-calibration is the most user-hostile finding. Calls with stated confidence
below 0.2 were right half the time — because low confidence co-occurred with
NEUTRAL, and neutrality was common. *Every single call above 0.2 confidence was
wrong: 0 for 16.* Confidence rose exactly when the system committed to a
direction, which is exactly where it failed. Over this window the confidence
score was not noise; it was an inverted signal.

== Two of six minds are constants

#figure(
  image("figures/fig5_archetypes.svg", width: 100%),
  caption: [Action distribution of each personality agent across all 31 runs
    (no fallbacks — this is genuine model output). The methodical investor
    never once deviated from HOLD; the whale — 35% of all capital weight —
    moved once.],
) <fig-archetypes>

@fig-archetypes shows the structural bug. The methodical investor chose HOLD in
31 of 31 runs; the whale in 30 of 31. Since aggregation weights each agent by
$"capital_share" times "confidence"$ and these two carry roughly 65% of capital
between them, the pressure aggregate was structurally starved of variance for
the project's *entire history*. This single finding explains much of
@fig-correlations: the aggregate cannot co-vary with anything when its heaviest
components do not vary. There *was* disagreement among the other agents (only
4/31 runs were unanimous) — it simply mapped to nothing.

== The adversarial layer scored no better

The game theorist made 16 trap calls; of its 8 high-conviction calls
(probability $gt.eq 0.60$), *one* resolved as called — and that one was the
first day of the record, the same day an early "42.9% beats all baselines"
narrative was briefly built on. On average, bull-trap days were followed by
*positive* returns and bear-trap days by *negative* ones — backwards from what
the labels assert. The numeric population engine, meanwhile, emitted NEUTRAL on
all 18 of its short-term days; its apparently respectable 61.1% is the
always-NEUTRAL baseline verbatim, i.e. a constant, not a forecaster — and its
medium-term output was the opposite constant (BULLISH $times 12$, scoring
0/12).

= Diagnosis: why it failed structurally

Small-sample caveats are real (n=30, one regime, one asset) and we do not lean
on the 23.3% as a precise estimate. What survives the caveats is a *pattern*
with a mechanism:

+ *LLMs always have an opinion.* Ask six language models "what would you do
  today?" and they will produce opinions every day, flat tape or not. The
  aggregation then converts opinions into a directional verdict. Nothing in the
  architecture had real probability mass on "nothing is happening today" — so
  the system manufactured 16 directional calls in a 59%-neutral month. More
  data does not fix this; a redesign might.
+ *The heaviest weight never moved.* The whale/methodical constancy is an
  architecture bug, not sampling noise, and it silently invalidated every
  pressure aggregate ever stored. A five-line query on day 3 would have caught
  it; it ran for a month inside a nine-call chain instead.
+ *Confidence measured commitment, not correctness.* The score tracked how
  directional the ensemble got — and directionality was precisely the failure
  mode — producing the 0/16 inversion.
+ *Complexity was not information.* Nine LLM calls, six archetypes, 384
  numeric agents, 29 GA genes — and $r approx 0.1$ against reality, while the
  simplest model in the building (XGBoost on nine features), kept only as a
  throwaway baseline, quietly outscored the entire apparatus.

= What we removed

Acting on the audit, on 2026-08-15 the project was reset to a simulation-only
core. Removed outright: the GA calibrator (one run, one durable insight — the
parameters are not identifiable from stylized facts alone — already extracted);
the numeric engine's daily forecast (a constant presented as a second opinion
is worse than no second opinion); the XGBoost pipeline and its echo in every
record; the separate Perplexity news feed (superseded by the newspaper); and
every customer-facing accuracy claim — removed, not caveated. The stored run
log was restarted under the clean schema; the audit document preserves the old
window's aggregates as the historical record. What stayed: the six-archetype
simulation chain, the newspaper pipeline, and — unchanged — the append-only
measurement apparatus. The system is now positioned as what the evidence says
it is: a daily behavioral *observatory* whose claims are limited to "the
simulation said X, the market then did Y."

= Lessons

+ *Test the null before building the system.* "Always NEUTRAL scores 57% here"
  was computable on day one, in five lines, for \$0. Knowing the bar is 57%
  — not 33% — reframes the thesis before 178 modules exist.
+ *LLM ensembles manufacture conviction.* Any "ask N models, aggregate"
  architecture needs an explicit, *tested* no-signal branch with real
  probability mass.
+ *Validate intermediate layers, not just outputs.* Per-agent action
  distributions would have exposed the frozen whale in three days.
+ *Complexity is not information.* Prefer the simplest model that can be
  honestly scored; make the complex one beat it before shipping it.
+ *Build the scoreboard first.* Append-only persistence before there was
  anything worth persisting is why the truth arrived in 25 days.
+ *Small samples cannot support good numbers or bad ones — but they can
  support structural findings.* "23.3%" is noisy; "the whale never moves" and
  "0/16 above 0.2" are not.
+ *Beware calibration-by-construction.* A realism gate defined on signs passed
  at one-eighth the target magnitude while a third stylized fact
  (`acf_return_1` $= +0.41$ vs $approx 0$) was badly violated. Pre-register
  magnitudes, not signs.

= Where we are now

The reset record began accruing on 2026-08-15 — one paper and one simulation
run per day, scheduled twice daily with an idempotent skip guard, at
\$0.12/day. The evaluation model is deliberately minimal: hit rate and
confidence calibration against realized closes at the ±1% band, denominator
always printed, a 30-day credibility floor before any aggregate is quoted. No
baselines were removed from the *scoring* — always-NEUTRAL still prints beside
every number, because the previous window taught us it is the number to beat.

Was the project worth it? As a product bet on behavioral edge: on this
evidence, no — and we say so without hedging. As an exercise in honest
instrumentation: the apparatus falsified its own product's central claim in 25
days, using its own data, with no hindsight. We think that is the standard
negative results in this space should be held to, and the reason this one is
worth publishing.

#v(1em)
#line(length: 40%, stroke: 0.5pt + rgb("#c3c2b7"))
#v(0.4em)
#text(size: 7.5pt, fill: rgb("#52514e"))[
  *Method note.* All scored-window numbers are from the 2026-08-14 reality
  audit: every stored run joined against realized closes from the
  project's `prices` table, one run per (date, engine) keeping the latest,
  ±1% band, forward returns only — no verdict was scored before it was stored.
  Figure 1 is regenerated from the same `prices` table; Figures 2–5 render the
  audit's aggregate tables. The raw pre-reset run rows were deleted by the
  2026-08-15 schema reset (owner decision, disclosed in the migration); the
  audit document is the canonical surviving record of that window.
]
