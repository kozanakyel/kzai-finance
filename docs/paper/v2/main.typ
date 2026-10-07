// KZAI v2 post-mortem paper — compile with:  typst compile main.typ kzai-v2-postmortem-v1.0.pdf
// Two-column arXiv-style layout, Typst 0.15. Same template as docs/paper/main.typ (v1).
// Every number is in figures/metrics.json, written by figures/make_figures.py from production rows.

#set document(title: "Thirty-Six Personas, Six If-Statements", author: "Uğur Akyel")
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
#show figure.where(kind: table): set figure.caption(position: top)
#show link: set text(fill: rgb("#1c5cab"))
#set table(stroke: none, inset: (x: 4pt, y: 2.6pt))
#show table: set text(size: 7.6pt)

#let affil(body) = text(size: 8.5pt, style: "italic", body)
#let rule = table.hline(stroke: 0.5pt + rgb("#898781"))
#let thin = table.hline(stroke: 0.3pt + rgb("#c3c2b7"))

// ---------------------------------------------------------------- title block
#place(top + center, scope: "parent", float: true, clearance: 1.6em)[
  #text(size: 15.5pt, weight: "bold")[
    Thirty-Six Personas, Six If-Statements:\ a Second Negative Result from an
    LLM-Based Market Crowd
  ]
  #v(0.9em)
  #text(size: 10pt)[Uğur Akyel]
  #h(0.6em) #affil[KZAI Finance — independent research]
  #v(0.3em)
  #text(size: 8.5pt, fill: rgb("#52514e"))[KZAI v2 post-mortem · report v1.0 · October 7, 2026 · observation window 2026-09-17 → 2026-10-03]
  #v(0.5em)
  #block(width: 82%)[
    #set par(justify: true)
    #set text(size: 8.5pt)
    #align(left)[
      *Abstract* — Our first post-mortem found that six LLM investor archetypes
      always produced an opinion, and that aggregating those opinions manufactured
      conviction from a flat tape. KZAI v2 took the opinion away. It replaced the
      vote with a _ledgered crowd_: 36 named personas with wallets, each returning
      one order a day from an ordered list of numeric triggers; a pure-arithmetic
      ledger applied every order, and the daily verdict was computed from net
      dollar flow with no language model voting. We ran it live for 17 days
      (612 persona-days, \$0.58 of model calls) through an 11% Bitcoin rally and
      audited every decision. Directionally it again lost to the lazy baseline
      (6 of 17 correct against 11 of 17 for always-NEUTRAL). The structural finding
      is new. A transcription of the prompts into plain Python predicates
      reproduces 611 of 611 decisions on four model families; inside the cautious
      and methodical cohorts the four models' action shares are identical to the
      percent; sizes sit on the
      prompt's worked example (33 of 33 risk trims at exactly 15%); the daily
      newspaper, the product's main input, caused 3 of 611 orders; and removing
      every trade in which the model's reading of text mattered changes one verdict
      in 17. Six of 17 days froze at 36 HOLD, partly because one cohort spent its
      cash from \$761,930 to \$26 in ten days. Each persona was an if-statement and
      the model was its interpreter. We describe the shadow evaluator that made this
      measurable, the interventions that broke unanimity but not determinism, and
      the redesign the evidence forced, gated on agency rather than accuracy. Read
      together, the two post-mortems say an LLM crowd fails both with too much
      freedom and with none; the design question is what, specifically, the model
      is allowed to decide, and how to prove that it decided it.
    ]
  ]
]

= Introduction

The founding bet of the project has not changed: _simulate the people in the
market_, publish every daily result before the outcome exists, and score it
against honest baselines. The first post-mortem @akyel2026v1 reported what
happened when six LLM archetypes, a market-maker agent and a game-theorist agent
voted on Bitcoin each day: 23.3% directional accuracy against 56.7% for saying
NEUTRAL every day, an anti-calibrated confidence score, and the heaviest capital
weight frozen at HOLD. Its diagnosis was that language models always have an
opinion, so an ensemble that asks "what would you do today?" manufactures
conviction whether or not anything is happening.

The obvious repair is to take the opinion away, and that is what KZAI v2 did. It
gave each simulated person money, state and an explicit list of the only
conditions under which they may act; HOLD became the default; the verdict became
arithmetic over the orders the people placed, NEUTRAL unless the money moved more
than 1% of the crowd's equity; no model voted. Each item answered a finding of the
first paper.

This paper reports a different failure. The crowd did exactly what its prompts
said, so exactly that a Python function reproduces every decision it made. We had
replaced an opinion generator with an interpreter: the model read a decision table
and executed it, and nothing that was supposed to make 36 people different (their
backstories, their pages of the newspaper, their journals, the model family each
ran on) could reach a decision.

Our contributions are:
+ a second negative result on a fully retained live record (17 days, every row
  kept, superseded runs included);
+ a cheap audit that measures _agency_ rather than accuracy, the shadow
  evaluator, and what it found;
+ a diagnosis that separates _heterogeneity_ (people behave differently) from
  _agency_ (the decision comes from the person), with a measured intervention for
  each;
+ the redesign that followed, and the gate it has to pass before any accuracy
  claim is made.

A note on names: the product generation is v2, but the persona population it ran
is stored as `btc-v1`; the next generation (v3) runs population `btc-v2`. Design
documents in the repository are numbered plans and are cited by number: plan 015
built v2, plan 018 is the intervention of @sec-plan018, and plan 019 built v3.

= Background: the first system and the bridge window

== v1 in one paragraph

Between 2026-07-13 and 2026-08-13 the v1 chain made nine LLM calls a day: a
scenario oracle, six archetype agents each reading its own sections of a curated
newspaper, a market maker and a game theorist, folded into a weighted vote
@akyel2026v1. On 2026-08-15 the project was reset to a simulation-only core; the
chain and its append-only record were kept.

== The bridge window (2026-08-15 → 09-15)

The reset changed the schema, the code and the documentation. It did not change
the outcome. The chain produced 21 runs while BTC rose from 63,019 to 75,584
(+19.9%, peak 81,272 on 09-03). Its short-term bias was right on 6 of 21 days
(28.6%), against 12 of 21 for always-NEUTRAL and 6 of 21 for persistence
(@fig-hitrates, left); its seven-day bias was right on 4 of 21, against 13 of 21 for
always-UP. Calls with stated confidence of at least 0.6 were right 4 times in 15.

The mechanism was a template. Sixteen of 21 days printed "bullish now, bearish
later", and on 17 of 21 the market maker called the crowd short while the game
theorist called a bear trap. The chain's arithmetic made the verdict a function of
one question, _did the population sell today?_: a selling population (weight 0.40)
made the market maker expect an upward liquidity hunt (0.25) and the game theorist
a bear trap (0.35), which outvoted it 0.60 to 0.40. The population itself could not
express the rally: 16 BUYs in 126 archetype decisions, the whale one buy against six
sells, the panic seller selling on 15 of 21 days. Meanwhile an input was half
missing: a provider spending limit left 13 of 24 papers with 4 of 6 sections from
08-28 on, which removed the technical and social columns that four of the six
archetypes read.

The audit of this window (2026-09-17) concluded that nothing in the chain had state
or money. Six prompts answered a question each day; nobody held a position
overnight, nobody had a P&L, nobody's order moved anything. An ensemble of prompts
converges on the prompts. KZAI v2 was designed that afternoon.

= The system under test

#figure(
  placement: top,
  scope: "parent",
  table(
    columns: (auto, 1fr, 1fr, 1fr),
    align: (left, left, left, left),
    rule,
    table.header([], [*v1* (2026-07-13 → 08-13)], [*v2* (2026-09-17 → 10-03), this paper], [*v3* (since 2026-10-04)]),
    thin,
    [Who acts], [6 archetype LLMs; a market maker and a game theorist LLM], [36 personas, 4 model families; each evaluates its archetype's trigger list], [38 people in 21 sub-types; reflexes in code, then an LLM judgement with cited evidence],
    [State], [none], [wallet, last five journal lines], [wallet, standing orders, ledger-derived experience, weekly beliefs, a social feed],
    [Size], [—], [model writes `size_pct`], [model states conviction; the ledger maps it to the person's own size table],
    [Verdict], [weighted vote of opinions], [net dollar flow beyond ±1% of crowd equity; no model votes], [as v2; belief balance and pent-up demand printed beside it],
    [Model calls per day], [9], [36 + an analyst note], [about 26 awake + talk, Sunday reflection, analyst],
    [Simulation cost per day#super[a]], [≈ \$0.035], [\$0.034], [\$0.06],
    [Days scored], [30], [17], [none yet (3 live)],
    [Failure found], [an opinion every day], [no decision of its own], [to be measured (@sec-v3)],
    rule,
  ),
  caption: [The three generations. v2 answered each finding of the v1 paper; this paper is about what that cost.
    #super[a] Model calls of the simulation step only; the daily newspaper is shared by all three and costs extra
    (v1's \$0.12 per day all-in included it).],
) <tab-systems>

== People and wallets

Thirty-six personas were minted from the six archetypes: head count by population
share (cautious 11, FOMO 9, methodical 7, speculator 5, panic 3, whale 1) and
wallet totals by capital share of a \$10M crowd (whale 35%, methodical 30%,
cautious 15%, FOMO 10%, speculator 7%, panic 3%), lognormal within a cohort, 48%
of the crowd's starting equity in BTC. Each person carried traits drawn once
(loss tolerance, patience, leverage, reading depth, a one-line backstory) and a
model. Models were stratified across cohorts so that the model would be a
recorded variable: `gpt-5-mini` and `gpt-5-nano` at low reasoning effort, and
`gpt-oss-120b` and `gpt-oss-20b` on Groq. All four had passed a benchmark of eight
stored days on correct JSON and the mechanically correct trigger.

== The decision contract

Every call received seven blocks in a fixed order: `me` (traits, cooling-off),
`market`, `sentiment`, `my_pages` (the person's slice of the day's newspaper at
their reading depth), `social` (yesterday's whale action and a census of what retail
did), `wallet`, and `my_journal` (their own last five lines). The archetype prompt
listed triggers in priority order (22 in all, four with a condition on text), a
size range and cap per trigger, and three worked examples (buy, sell, hold) with
wallet states. The instruction was explicit:

#block(inset: (left: 8pt), text(size: 8.3pt)[_"Act ONLY on a trigger listed below.
Check them in the order written; the FIRST trigger whose conditions are ALL true
wins. Verify every numeric condition against the input."_])

The answer named the trigger, the action, a `size_pct`, a confidence and a journal
line. This was deliberate. In the design benchmark the models had picked the wrong
trigger on conflict days, chased when they should have capitulated, and invented
numbers; ordering the triggers fixed all three. The design bought auditability with
determinism, knowingly.

== Ledger, verdict and the computed adversaries

`core/crowd/ledger.py` applied every order at the day's price: archetype caps,
10 bps fees, a \$5 minimum order, then mark-to-market, P&L, drawdown, losing streak
and a derived mood. The verdict was `neutral` unless net flow exceeded 1% of crowd
equity. The market maker became a book that took the other side of the net flow and
was marked daily; the game theorist became a payoff matrix of forced flows at ±3%
and ±5% computed from each archetype's rules. A separate analyst call wrote the
day's note from the computed numbers only and never fed back. Everything below the
persona calls is arithmetic, so any stored day replays at \$0.

== Operations

The two newspaper sections lost in the bridge window were rerouted (social pulse
through a domain-filtered web search, technical trading through a compound search
model); 14 of the 17 scored days had all six sections and three had five. Until
2026-09-30 the cron ran at about 15:20 UTC and priced an open daily bar (12 of 17
scored days); from 10-01 it ran after the 00:00 UTC close. Persona calls averaged
2,367 tokens in and 503 out; the 17 scored runs cost \$0.58, and \$0.68 with the
three superseded runs.

= The measurement apparatus

Everything from v1 carried over: append-only runs, no backfilled searches,
nullable statistics, baselines printed beside every rate. v2 added three things.

*Per-person rows.* Each `persona_days` row stores the state before, the hash of
the exact input, the decision, the order as filled, and the state after. A person's
current state is their latest row.

*Replay and the latest-run policy.* A replay re-reads the newspaper stored on that
day and never searches; it is labelled `replay`. When a day is run twice the newer
run is the record, and the older row stays as evidence.

*The shadow evaluator.* On 2026-10-01 we transcribed every trigger in the persona
prompts into a plain Python predicate, about sixty lines per rule version, frozen
as version `015` (before 2026-09-30 20:13 UTC) and `018` (after). Each stored
decision is evaluated on exactly the inputs that person saw: market and sentiment
from the run payload, the wallet from `state_before`, `me` from the stored traits,
and the retail census rebuilt from the previous run's orders. The rebuilt inputs
hash-match the stored `input_hash`. Four conditions need the model to read text (a
"concrete alarm" in the cautious investor's pages, an "alarming item" for the panic
seller, the wording of the retail census for the whale and the FOMO trader); for
those the rule is evaluated both ways, and a model answer that matches either
counts as a match. The evaluator also records each person's capacity (whether they
had the cash or coins to trade at all). Since 2026-10-04 it runs after every
stored run and its one-line summary is printed beside the head count in the mail,
the app and the API.

The evaluator is not a model of the model. It is the prompt read literally. If it
reproduces the model's decision, the model added nothing to that decision that the
prompt had not already fixed.

= The observation window

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig1_window.svg", width: 100%),
  caption: [The v2 window. Top: BTCUSDT settled daily closes with each day's
    verdict. Bottom: the crowd's heads per day (latest run per day; R = a replay
    run, see @sec-plan018). Six of 17 recorded days are 0/0/36; a seventh, 09-28, was
    0/0/36 in its live run before the re-run.],
) <fig-window>

@fig-window shows the tape: 76,349 → 84,742 (+11.0%) between the 09-17 and 10-03
closes, two +6% days (09-18 and 09-21), a peak of 86,595 on 09-21, and then a
twelve-day plateau. Daily $sigma approx 2.2%$; 11 of the 17 next-day moves closed
inside the ±1% band.

The record holds 20 runs for 17 days. Three were superseded: the live runs of
09-28 and 09-29, re-run as replays after a rule change (@sec-plan018), and the first live
run of 09-30, run again the same evening. One of 612 persona calls failed and was
recorded as a flagged HOLD (invalid JSON). Before the live record began, a 33-day
replay of 08-15 → 09-16 had been run on fresh wallets; it was deleted on 2026-09-17
when the owner chose a clean start from live days only, and nothing in this paper
uses it.

= Results

== Direction is still not there

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig2_hitrates.svg", width: 100%),
  caption: [One-day directional hit rate against the lazy baselines, settled
    closes, ±1% band. Left: the v1 chain in the bridge window. Right: the v2
    ledgered crowd. Dashed line: a random one-in-three guess. Persistence predicts
    that tomorrow repeats today's direction.],
) <fig-hitrates>

Scored on settled closes, the verdict was right on 6 of 17 days (35.3%) against 11
of 17 (64.7%) for always-NEUTRAL, 6 of 17 for persistence and 4 of 17 for always-UP
(@fig-hitrates). The crowd evaluator in the repository anchors each day at the price
the run itself saw, which for 12 days was an intraday price; on that anchor it is 7
of 17 (41.2%) against 10 of 17 (58.8%). Either way the ordering is the same, and
under a random one-in-three null $p(gt.eq 6 "of" 17) = 0.52$: the record cannot
distinguish the crowd from guessing.

One v1 lesson did land: the system now says NEUTRAL when little happens (8 of 17
verdicts, against 3 of 21 in the bridge window). When it committed to a direction
it was right 2 times in 9.

== Money: the crowd held its starting mix

#figure(
  image("figures/fig6_cohorts.svg", width: 100%),
  caption: [Return of each cohort over the window, marked at the ledger's own
    prices: what its starting cash/BTC mix would have returned untouched (open)
    against what the ledger made of it (filled). Labels: starting BTC share of
    equity. Dashed: 100% BTC.],
) <fig-cohorts>

The crowd ended at +5.56% against +10.29% for holding only BTC at the ledger's
marks (+10.99% on settled closes). That comparison is unfair to a crowd that
started 52% in cash. The fair one is the starting mix held untouched: +4.93%. Seventeen
days of 36 people trading added 0.63 percentage points, and @fig-cohorts shows where
they came from. The two cohorts that went most aggressively into BTC during a rally
(FOMO +3.15 pp, speculators +3.37 pp) beat their own starting mixes; the cautious
investors (−0.29 pp) and panic sellers (−0.17 pp), who trimmed into it, lagged.
That is exposure to an up-move, not timing.

The market-maker book took the other side: short up to 14.6 BTC against the crowd's
buying, it ended at −\$61,779 after \$3,677 in fees. The payoff matrix labelled the
day "shorts exposed" on 17 of 17 days. It applied archetype constants to everyone,
so its label could not move. Like v1's whale, it was a constant reported as a
reading.

== An echo, not a forecast

#figure(
  image("figures/fig7_echo.svg", width: 100%),
  caption: [Gross flow as a share of crowd equity against the size of the
    same day's move (left) and the next day's (right), 17 days.],
) <fig-echo>

The bridge-window audit had left one hint: the share of the crowd holding
correlated at $-0.44$ with the size of the next day's move. It did not replicate
($r = +0.07$). What the v2 crowd's activity does track is the move that already
happened: gross flow against the same day's absolute move gives $r = +0.79$, and
against the next day's $r = -0.14$ (@fig-echo). Almost every trigger is a predicate
on `price_change_24h_pct`, so this is what the triggers compute.

== Six behaviours, not thirty-six

Of 85 cohort-days with more than one member, 79 were unanimous in action and 79
in trigger. Among the 26 cohort-days in which anyone acted, 20 were unanimous.
Every one of the six splits has a cause other than personality: a wallet (two
speculators holding positions up more than 8% took profit while the rest bought
or held, 09-21 and 09-22), a personal threshold introduced by the plan 018
intervention (FOMO, 09-28 and 10-02), or the panic seller's one text condition
(09-28 and 10-02). Nine further FOMO decisions to BUY could not be filled because
the person had less than the \$5 minimum (@sec-freeze); the head count showed them
as HOLD.

The journals read like one template. Content-word overlap (Jaccard, words longer
than three letters) between journals of the same cohort on the same day averages
0.177; between the same cohort on _different_ days it is 0.170. Of 611 journals,
84 (14%) share any content word with the writer's own backstory.

== The model is not a variable

#figure(
  image("figures/fig3_models.svg", width: 100%),
  caption: [Decision shares of each model inside three cohorts over the 17
    days. Within the cautious and methodical cohorts the four model families are
    identical to the percent.],
) <fig-models>

The population was stratified so that the model could be studied as a variable.
@fig-models shows the answer. The eleven cautious investors run on four model
families; each family's decisions split 6% BUY, 18% SELL, 76% HOLD. The methodical
investors split 29 / 6 / 65 on every family. The FOMO families differ only in
four take-profit sales, each at the seller's personal threshold. A model that passes a
rule-following benchmark is interchangeable, because the benchmark is the job.

== Sizes come from the example

#figure(
  image("figures/fig4_sizes.svg", width: 100%),
  caption: [`size_pct` written by the model for every trigger that fired at
    least twice, against the prompt's range (gray band) and the worked example
    (black tick), if the prompt had one for that trigger.],
) <fig-sizes>

Where a trigger's worked example sits inside its range, sizes sit on the example
(@fig-sizes): `risk_alarm_trim` (range 10–20%, example 15) 33 of 33 at 15;
`overbought_trim` (10–30, example 20) 7 of 7 at 20; `breakout` (40–80, example 70)
6 of 8 at 70. Where a trigger had no example, sizes still collapse onto one value:
the panic seller's `headline_shock` 3 of 3 at 80, the value of that prompt's other
selling example; the speculator's take-profit 4 of 4 at 80; the methodical
pullback buy 30 of 35 at 7–8. The FOMO chase is the widest, 70–85 around an
example of 75, plus 18 decisions at the 20% cap that the prompt imposes after two
losing days. The confidence each answer carried was read by nothing: not the
ledger, not the aggregation, not the verdict.

== The freeze, and the cohort that ran out of money <sec-freeze>

#figure(
  image("figures/fig5_fomo.svg", width: 100%),
  caption: [The nine FOMO traders: cohort cash after each day (bars, log scale)
    and BTC share of cohort equity (line). Dashed: nine times the ledger's \$5
    minimum order.],
) <fig-fomo>

Six of 17 recorded days ended 0/0/36, and seven of 17 live runs did. There were two
causes.

*A dead band.* Every trigger in every prompt needs a price move: a 24-hour change
beyond ±2–3%, a seven-day trend, an RSI extreme, or volatility above 4. On a quiet
tape nobody has a reason, with or without cash. 09-17 and 09-19 froze while the
FOMO cohort still held \$761,930 and \$182,637 in cash.

*An all-in cohort with no exit at a gain.* Under rule version 015 the FOMO chase
fired on `sentiment.trader > +0.4` alone. Trader sentiment read between +0.50 and
+0.75 on 14 of the 16 days from 09-18 on, so the nine traders bought 70–85% of
whatever cash remained, on up days and flat days alike (@fig-fomo): \$761,930 →
\$182,637 → \$45,229 → \$10,392 → … → \$26 on 09-27, with the cohort's BTC share
going from 24% to 100%. On 09-24, 09-25 and 09-27 three of them decided to BUY and
could not pay. Their only exit was capitulation, which needed a loss; at +4%
nothing could fire. The rest of the crowd was not broke: on 09-30 it held \$5.03M in cash,
48% of its equity, and simply sat inside its thresholds on a sideways tape.

== The agency audit

#figure(
  table(
    columns: (1fr, auto),
    align: (left, right),
    rule,
    table.header([*Over the 17 scored runs (612 persona-days)*], [*Result*]),
    thin,
    [Model's action equals the rule's], [*611 / 611*],
    [Model's trigger and action equal the rule's], [611 / 611],
    [… on each of the four model families], [100% each],
    [All 20 stored rows, superseded runs included], [719 / 719],
    [Persona-days where reading text _could_ change the answer], [25 (4.1%)],
    [… where the model's reading created a trade], [4],
    [… of which the newspaper caused], [3],
    [Verdicts changed if those 4 trades are removed], [1 of 17],
    [Verdicts changed if all sizes are also set to the range midpoint#super[a]], [2 of 17 runs],
    rule,
  ),
  caption: [The shadow evaluator against the stored record. A failed call (1)
    is excluded from the denominator. #super[a] Research note of 2026-10-01, over
    the 17 runs stored for 09-17 → 09-30, superseded runs included.],
) <tab-audit>

@tab-audit is the paper's central result. On every scored decision, the model's
action and trigger equal what the transcribed prompt says, on all four model
families. In 25 persona-days a text condition was in play, 24 of them the panic
seller's `headline_shock`; the model used that freedom to trade four times. Once
the whale faded a retail census that said nine of nine FOMO traders had bought
(−\$156,324, 09-21). Three times a panic seller read an alarming item in the
newspaper (−\$23,785 on 09-28, −\$21,606 on 10-02). The 09-28 sale was itself a
resampling: the same model on the same paper held in that day's live run.

Remove those four trades and keep every other order as the model sized it, and
16 of 17 verdicts are unchanged; the exception is the 09-28 replay, whose net flow
goes from −1.04% to −0.81% of equity and its verdict from bearish to neutral. The
2026-10-01 research note made the stronger counterfactual of replacing every size
with the midpoint of its prompt range as well; over the runs stored up to 09-30
that changed 09-21 too. In plain terms: the verdict of a crowd of 36 model-driven personas was,
on all but one day in seventeen, the verdict of six if-statements. What the models
contributed beyond the table was a size copied from an example, a confidence
nothing read, and a sentence paraphrasing the trigger's numbers.

= Interventions inside the window

== Personal thresholds (plan 018, 2026-09-30) <sec-plan018>

The first response targeted the FOMO cohort. The chase now needs a move
(`sentiment.trader > me.chase_sentiment AND price_change_24h_pct >
me.chase_min_move_pct`); a new `take_profit` sells 20–50% at the person's own target
on a flat or red day; four thresholds are drawn per person; the ledger enforces each
person's own buy cap; an unfilled trade becomes a run warning. The days that
prompted it were re-run: 09-28 and 09-29 as replays, 09-30 as a second live run.
09-28 became 0/2/34 and bearish (FOMO-01 took profit at +4.99% against its own
4.74%; PANIC-02 sold on a headline).

These three days are not out-of-sample and are flagged wherever they are scored.
The rule changed after the days were seen, and the replays read the settled daily
bar while the original live runs read an open one: on 09-28 the move was −1.81% at
run time and −1.19% at the close. The schedule moved after the close the same
evening, so from 10-01 live and replay read the same bar. The intervention broke
FOMO unanimity on two days. The audit still reproduces every decision under rule
version `018`: different if-statements, still if-statements.

== Sampling instead of reasoning (2026-09-22)

An outside-the-repository experiment replaced each persona's call on the first six
live days (216 persona-days, \$0.015) with a hosted choice model that returns a
probability for each option (TypeSafe System One, `jev-1.13.0`), asked for
P(BUY, SELL, HOLD | person, day). Cohort-day unanimity was 0.93 for the stored LLM
decisions, 0.83 taking the choice model's most likely option, 0.58 sampling from its
probabilities and 0.35 sampling at a flatter temperature. Cohort equity stayed within
±1.5% of the LLM run under every rule, and the day's buy/sell/hold heads were nearly
the same. Adding per-person numeric lines to the input barely moved it (0.87 most
likely, 0.55 sampled): on shock days every cautious person sat at 0.84–0.98
probability of acting even when their own volatility line was above the day's
volatility. The dispersion came from the dice, not from the model reading the person.

Together these say that heterogeneity is cheap and agency is not. Thresholds,
sampling and attention make 36 people behave differently without asking a model
anything @granovetter1978threshold @kirman1993ants @brock1998heterogeneous. None of
them makes a decision the person's own.

= Diagnosis

The small-sample caveats of the first paper apply in full; what follows rests on
structure, not on rates.

+ *The prompt was a decision table, and the models executed it faithfully.* The
  ordered-trigger contract was built to stop the models inventing reasons, and it
  succeeded completely. That success is the failure: a decision that a function
  reproduces is not the model's.
+ *Shared inputs against shared thresholds make a step function.* `market.*` and
  `sentiment.*` are the same for all 36 people, and of the 22 trigger conditions
  only four read a per-person number. With one threshold per archetype the
  collective outcome is nobody or everybody @granovetter1978threshold.
+ *Worked examples define the mode.* LLM populations collapse to the modal answer
  unless they differ structurally in what they see, hold or remember
  @hu2024persona @li2025dasman @xiao2026chameleon @fu2026hivemind. We removed every
  structural difference from the decision path and then supplied the mode as an
  example.
+ *Every reason to act was a price move.* Activity is therefore an echo of the day
  (r = +0.79), and quiet days freeze. Real crowds also trade for reasons that are not
  the tape: a salary arriving, a savings plan's Monday, a rebalancing rule, a friend's
  post, boredom @barber2008attention.
+ *Money could run out but not come back.* An all-in cohort with no exit at a gain
  and no new cash is out of the market until it loses. The ledger modelled spending,
  not the life of capital.
+ *Nothing that makes a person a person could enter a predicate.* Backstory,
  journal, pages, mood and model family appeared in the input and in none of the
  conditions, so none of them could change a decision. The product's description, that
  36 personas read their own slice of the paper and each returns one order, was not
  true in substance.

Set beside the first paper, the two failures are mirror images. v1's agents had
freedom without accountability: an opinion every day, nothing at stake. v2's had
accountability without freedom: every order audited, no decision left to make.

= What changed: v3 <sec-v3>

The research note of 2026-10-01 compared the design with LLM market and agent
systems that do produce agency. TwinMarket gives each investor a
belief–desire–intention loop over posts and news @yang2025twinmarket; Generative
Agents and FinMem make memory and reflection the carrier of identity
@park2023generative @yu2023finmem; the market simulations of Lopez-Lira and of
Hashimoto et al. let the model decide while prices and fills follow rules
@lopezlira2025trade @hashimoto2025abm. Behavioural finance makes personal experience
a measured driver of individual decisions @malmendier2011depression
@kaustia2008experience @shefrin1985disposition @odean1998reluctant. The common
pattern is the reverse of v2: *rules for mechanics and guardrails, the model for
interpretation, memory for identity.*

Plan 019 implemented that on 2026-10-04 and v3 has run daily since:

- *Reflexes and a capital lifecycle in code.* Each person's own stop, take-profit
  target, rebalancing band and savings schedule run on the marked wallet before
  anyone is asked; scheduled deposits arrive, disclosed and never counted as flow or
  P&L. A reflex fill is labelled as such and the model is not called.
- *Judgement instead of a checklist.* No trigger list and no size number. The answer
  is evidence (quotes that must appear in the person's pages, numbers that must be in
  their input; a validator repairs once, then records a flagged HOLD), a read
  (bullish, bearish or unclear), an action, a conviction mapped by the ledger to the
  person's own size table, optional standing orders, a post, direct messages and a
  journal.
- *People with homes.* 38 people in 21 sub-types (the whale split into three), each a
  folder with a configuration, a first-person card and a voice, changed only by
  reviewed diff.
- *Tools, talk, attention and memory.* Read-only tools with a budget; an early round
  whose posts and messages reach the later round the same day; a seeded attention
  draw (a person asleep is a counted HOLD); first-person experience facts computed from
  the ledger; and a Sunday reflection that may keep only beliefs citing one of those
  facts. Beliefs never change caps or sizes.
- *Belief beside the verdict.* Every judging person's read is rolled into a belief
  balance and pent-up demand printed next to the money verdict, never inside it.

The gate for v3 was defined on agency, not accuracy (@tab-gate), and measured on
four stored days (09-29 → 10-02) with two re-test samples, a paper ablation and a
card swap per day: 20 replays, \$0.94, nothing stored. The crowd passes every gate.
The cautious pilot alone fails two, for a structural reason: on four quiet days both
a cautious person and the rule table say HOLD. The frozen days melt in replay: the
v2 record's 0/0/36, 0/0/36, 0/0/36 and 7/5/24 for 09-29 → 10-02 became 14/3/21,
9/4/25, 16/2/20 and 12/5/21.

#figure(
  table(
    columns: (1fr, auto, auto, auto),
    align: (left, right, right, right),
    rule,
    table.header([*Agency metric*], [*v2 record*], [*v3 replay*], [*Gate*]),
    thin,
    [Rule-reproducibility vs version 018], [100%], [63% of 150], [below 70%],
    [Test–retest agreement], [—#super[a]], [81% of 149], [≥ 80%],
    [Between-person ICC], [—], [0.72], [≥ 0.5],
    [Decisions changed by removing the paper], [3 of 611#super[b]], [15% of 146], [≥ 15%],
    [Card swap: pairs following the card], [—], [2 of 4], [≥ 30%],
    [Grounding (evidence verified)], [—], [100%], [≥ 95%],
    [Archetype ordering preserved], [yes], [yes], [every pair],
    [Model cost per day], [\$0.034], [\$0.047], [≤ \$0.30],
    rule,
  ),
  caption: [The v3 gate (plan 019 stage 3), measured on four replayed days.
    #super[a] Not measured; the one resampled decision we have (PANIC-02, 09-28)
    disagreed. #super[b] Trades the newspaper caused, not an ablation.],
) <tab-gate>

The first three live v3 days are descriptive only and are not scored here. Heads
were 13/4/21, 8/8/22 and 6/3/29, with 13, 3 and 4 people asleep and four reflex or
schedule fills. Rule-reproducibility was 62 of 89 judged decisions (70%); 5 of 17
cohort-days among judging people were unanimous; 89 of 89 non-failed answers passed
the evidence check. In 24 of 90 judgements the person's read and their action
differ (for example, 11 bearish reads with a HOLD), which is the "belief without
action" the design now records rather than hides. Tools were used on 3 of 114 rows,
and on 10-05 and 10-06 the newspaper's social and technical sections came back
empty: an open input fault of the kind the bridge window taught us to watch.

= Lessons

+ *Measure agency, not only accuracy.* If a function reproduces your agent, you do
  not have an agent. A shadow evaluator costs nothing, runs on stored inputs, and
  should exist from the first day of any LLM-persona system.
+ *Heterogeneity and agency are different goals.* Thresholds, sampling, attention and
  networks buy heterogeneity without a model call. Only a decision the rules leave
  open justifies one per person.
+ *Swap the model as an experiment.* When four families produce identical action
  shares, the model is not in the loop.
+ *Worked examples are anchors.* Show the output's format; never show a number the
  model can copy.
+ *Put risk mechanics in code and disclose them; put interpretation in the model and
  make it cite evidence.* The record should say "the stop fired", not "the model
  chose to sell".
+ *Money has a lifecycle.* It must be able to run out, be banked and arrive. A ledger
  that only spends will freeze.
+ *Disclose re-runs where they are scored.* A day re-run after the rule changed is not
  out-of-sample, and the record has to say so on the day itself.
+ *Small samples support structural findings, not rates* (again). "6 of 17" is noise;
  "611 of 611" and "33 of 33 at 15%" are not.

= Limitations

The window is 17 days of one asset in one regime: a two-step rally and a plateau.
No rate in this paper is a precise estimate. The shadow evaluator was written by the
team that wrote the prompts; it cannot have been fitted to the model, because its
rule versions are frozen and it runs on stored inputs, but its handling of text
conditions is generous (either reading counts as a match), which could inflate
matches by at most 25 of 611. Twelve of 17 live runs priced an open bar; we report
both anchors. Three days were re-run after a rule change. The deleted 33-day
pre-live replay is not used. The choice-model experiment ran outside the repository
by owner decision, and its numbers come from the session record. The v3 gate rests
on four replayed days and three live ones.

= Where we are now

v3 has written one row per person per day since 2026-10-04; `btc-v1`, the v2
population, has stopped and stays stored and scored. The public site and the
read-only API serve the v3 record, the rule-check line beside every head count, and
the belief balance beside every verdict. The next paper's question is not whether
the crowd predicts Bitcoin. It is whether a person decides: the agency table per
cohort at 30 live days, whether a post changes a later decision on the same day,
whether beliefs cite their facts, and, unchanged, the always-NEUTRAL baseline printed
beside every verdict, because two windows have now taught us that it is the number
to beat.

#v(1em)
#line(length: 40%, stroke: 0.5pt + rgb("#c3c2b7"))
#v(0.4em)
#text(size: 7.5pt, fill: rgb("#52514e"))[
  *Method note.* Every number in this paper is recomputed by
  `docs/paper/v2/figures/make_figures.py` from the production tables (`crowd_runs`,
  `persona_days`, `personas`, `crowd_run_audits`, `simulation_runs`, `prices`,
  `daily_newspapers`), read on 2026-10-07, and written to `figures/metrics.json`.
  One run per day (the latest); ±1% band; directional scores on settled daily closes
  unless the text says otherwise; P&L at the ledger's own fill prices. The v3 gate
  (@tab-gate) is quoted from plan 019 §7 and the choice-model figures from the
  2026-09-22 experiment record; neither is recomputed here. Not financial advice.
]

#v(0.6em)
#set text(size: 7.6pt)
#bibliography("refs.bib", title: "References", style: "ieee")
