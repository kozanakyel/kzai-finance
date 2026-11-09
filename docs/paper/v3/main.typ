// KZAI v3 report — compile with:  typst compile main.typ kzai-v3-postmortem-v1.0.pdf
// Two-column arXiv-style layout, Typst 0.15. Same template as docs/paper/main.typ (v1) and v2/main.typ.
// Every number is in figures/metrics.json, written by figures/make_figures.py from production rows,
// or in the two measurement files beside it (the live paper preview and the SOL test day).

#set document(title: "A Society Layer for LLM Market Agents", author: "Uğur Akyel")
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
    A Society Layer for LLM Market Agents:\ Life Histories, Memory and Changing Social Ties\ in an Agent-Based Simulation of a Crypto Crowd
  ]
  #v(0.9em)
  #text(size: 10pt)[Uğur Akyel]
  #h(0.6em) #affil[KZAI Finance — independent research]
  #v(0.3em)
  #text(size: 8.5pt, fill: rgb("#52514e"))[KZAI v3 report · report v1.0 · November 9, 2026 · observation window 2026-10-04 → 2026-11-08]
  #v(0.5em)
  #block(width: 82%)[
    #set par(justify: true)
    #set text(size: 8.5pt)
    #align(left)[
      *Abstract* — The second report found that a crowd of LLM personas, each given a
      checklist of numeric triggers, was a set of if-statements: a Python transcription of
      the prompts reproduced 611 of 611 decisions. Its successor, the persona crowd
      `crowd-v2` (38 people), replaced the checklist with judgement, reflexes in code, tools, talk and
      weekly beliefs, and ran live for 36 days (2026-10-04 → 11-08) while Bitcoin fell
      12.5%. The same rule table now reproduces 61.8% of its decisions, and when a cohort
      acted, its members acted identically on 11 of 163 cohort-days (6.7%), against 20 of 26
      for the checklist crowd. Its directional calls were right on 13 of 23 days. Yet the
      people still read as cards: type labels and thresholds in every prompt, beliefs that
      became rules, a follow graph that never changed, one moment a day, and a newspaper that
      copied a Bitcoin query example for months and missed a story that moved the whole
      market. This report describes the society layer built to replace it, `crowd-v3`: 38 written
      lives of 2,255–3,336 words with no type label, a relations ledger, layered personal and
      shared memory, two wake-ups a day decided by a choice model and voiced by a language
      model only when words are needed, and a newspaper split into a global edition and a
      per-coin desk with a 10–15 search budget. A 36-day backfill of `crowd-v3` (35 replayed
      days, so artificial) called direction on 13 days and was right on 8, warmed from 43% to
      80% of `crowd-v2`'s weekly orders as its memory filled, formed its first follows around
      the person who cited sources, and recorded imitation by name. A full day costs \$0.38
      and 3.6 minutes. The crowd went live on these mechanics on 2026-11-09.
    ]
  ]
]

= Introduction

KZAI simulates the people in a market, publishes each day's result before the outcome
exists, and keeps every row. Its product is not a forecast. It is an account of how a
population of different people turns individual decisions into a collective mistake, and
of why, on a given day, the crowd was wrong. The first report @akyel2026v1 showed that
language models asked for an opinion always have one. The second @akyel2026v2 showed the
opposite failure: models handed a decision table execute it, and a crowd built that way is
a function, not a population.

The second report closed by naming the next system, plan 019, and the question it had to
answer: does a person decide? That system ran as the persona crowd `crowd-v2` for 36 live
days. This report gives its record and then explains why, on the strength of that record,
we replaced it rather than tuned it. Its replacement, `crowd-v3`, is a society of written
lives that wake up twice a day, remember, follow one another and read a newspaper that is no
longer written around one coin.

Our contributions are:
+ the 36-day live record of the persona crowd, scored against the same baselines and the
  same rule-table audit as before;
+ a design for LLM people whose identity is carried by a written life and by memory rather
  than by a type card, with a measured account of each mechanism's cost;
+ a choice-model-plus-language-model split for intraday behaviour: a decision model returns
  probabilities, a seeded draw picks, and words are generated only when needed;
+ a newspaper architecture with a discovery step, an editor and a hard search budget, and a
  documented case of the failure it fixes;
+ an honest 36-day backfill of the new society, labelled as such, with the costs and run
  times of a live day.

*A note on names.* The record stores populations by id: `crowd-v1` is the checklist crowd of
the second report, `crowd-v2` the persona crowd (plan 019, called "v3" there), `crowd-v3` the
written lives. This report uses the ids throughout. It is the v3 report in the series because
it closes the persona crowd's window and opens the society that followed.

= The persona crowd (`crowd-v2`)

Plan 019 kept the ledger, the arithmetic verdict and the market-maker book of the second
report and changed what a person is. Thirty-eight people in 21 sub-types each had a folder:
a configuration, a first-person card and a voice. Each person's stop, take-profit target,
rebalancing band and savings schedule ran in code on the marked wallet before any model was
called; a reflex fill was labelled and the model was not asked. Everyone else awake was
asked for judgement: evidence quoted from their inputs, a read (bullish, bearish, unclear),
an action, a conviction mapped by the ledger to their own size table, standing orders, a
post, direct messages and a journal line. A validator checked each quote against the input,
allowed one repair and otherwise recorded a flagged HOLD. Read-only tools (a newspaper
section, price history, their own history, the feed, a web search for a few) had a daily
budget. An early round's posts reached the later round on the same day, a seeded draw put
some people to sleep, and on Sunday each person could keep beliefs that cited a fact from
their own ledger.

#figure(
  placement: top,
  scope: "parent",
  table(
    columns: (auto, 1fr, 1fr, 1fr),
    align: (left, left, left, left),
    rule,
    table.header([], [`crowd-v1` · checklist (2026-09-17 → 10-03)], [`crowd-v2` · persona agents (10-04 → 11-08)], [`crowd-v3` · written lives (since 11-09)]),
    thin,
    [Who a person is], [an archetype's trigger list], [a sub-type card, type label, thresholds, a backstory summary], [a written life (2,255–3,336 words), life facts, a voice; no type label],
    [When they act], [once a day], [once a day, two rounds], [two wake-ups (words) and the close (money)],
    [What they remember], [last 5 journal lines], [last 5 journal lines, weekly beliefs as rules], [14 days of journal, 8 weekly and all monthly notes, a notebook tool, society memory],
    [Who they follow], [—], [fixed], [a relations ledger; follow and unfollow],
    [What they read], [6 sections, 1–4 per person], [the same paper], [global edition + coin desk; front page for all, 3+ sections in full],
    [Checks on what they say], [trigger names], [evidence validator, repair, flagged HOLD], [none; "never invent a number" stays in the prompt],
    [Model runtime], [4 families], [Haiku (all people since 10-18), own tool loop], [Haiku via PydanticAI, DeepSeek Flash fallback, prompt caching],
    [Rule table reproduces], [611 of 611 (100%)], [725 of 1,174 (61.8%)], [965 of 1,200 (80.4%)#super[a]],
    [Acting cohort-days unanimous], [20 of 26], [11 of 163 (6.7%)], [1 of 116 (0.9%)#super[a]],
    [Model cost per day], [\$0.034], [\$0.070], [\$0.142 close + \$0.039 wake-ups#super[a]],
    rule,
  ),
  caption: [Three crowds. `crowd-v1` figures are from the second report @akyel2026v2.
    #super[a] On the 36-day backfill (@sec-backfill), 35 of whose days are replays.],
) <tab-systems>

= What 36 live days showed

== The tape and the verdicts

Between the 10-04 and 11-08 closes Bitcoin fell from 86,513 to 75,676 (−12.5%), in two legs
with a rebound between them (@fig-window). `crowd-v2` returned 11 bullish, 12 bearish and 13
neutral verdicts, one per day, all live.

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig1_window.svg", width: 100%),
  caption: [The window. Top: BTC close, with the next-day move after the four largest days.
    Bottom: each crowd's verdict that day (▲ bullish, ▼ bearish, · neutral). `crowd-v2` ran
    live; `crowd-v3` is the backfill of @sec-backfill.],
) <fig-window>

Scored the way the record has always been scored (the next settled close, a ±1% band, NEUTRAL
correct inside it), the verdict was right on 9 of 35 days against 21 of 35 for always-NEUTRAL.
Most days moved less than 1%, so a crowd that calls direction is mostly measured against a
band it cannot reach: of its 23 directional calls, 3 met the band. Read for direction alone,
the 23 calls were on the right side of the next close 13 times (56.5%). We report both. The
second measure is the one the product uses, because the question it answers is which way the
crowd leaned and whether the market agreed; the first is the one an evaluator of forecasts
would use. Neither is large enough to estimate a rate. Under a fair coin, 13 or more of 23
has probability 0.34; the record needs one to two years before a rate means anything, and
the system is not built to be a signal.

== The days that matter

The days the product exists for are the large ones. Before the 11-04 close the crowd was
bullish with 13 people buying; the next day fell 5.55%. Before 10-21 it was bullish with 13 buyers and no sellers; the next day fell 3.24%.
These are the patterns behavioural finance names: buying the large green candle and selling
the next day at a loss @odean1998reluctant @barber2008attention. The record shows them with
names attached, which is what the analyst note is for.

== Was there a person in the decision?

The second report measured agency with a shadow evaluator: its rule table, frozen, applied to
the stored inputs. On the checklist crowd it matched 611 of 611 decisions. On `crowd-v2` it
matched 725 of 1,174 (61.8%), and the people traded 410 times where the table would have
traded 177. The table and the people still agree on most quiet days, because both say HOLD;
they disagree when anyone acts.

Unanimity tells the same story from the other side. Of 215 cohort-days with more than one
member deciding, 63 were unanimous, 52 of them on HOLD. Of 163 cohort-days on which
anyone in the cohort bought or sold, 11 were unanimous (@fig-unanimity). The checklist crowd's
figure was 20 of 26 @akyel2026v2. The persona crowd is a population in the sense the second
report asked for: inside a cohort, people did different things on the same day.

#figure(
  image("figures/fig3_unanimity.svg", width: 100%),
  caption: [Cohort-days on which every deciding member took the same action (all, and those
    where anyone traded), and the share of decisions the frozen rule table reproduces.],
) <fig-unanimity>

== What was still wrong

The record also showed the limits of a person defined by a card. Each prompt carried the
type label, the sub-type's thresholds and a one-paragraph summary of a backstory, and people
wrote like their type: in a life-mode test on three stored days, 33 of 93 journal lines opened
with the ticker, against 1 of 94 once the label and the summary were removed (session record,
2026-11-08). Sunday beliefs, meant as reflection, were written as conditions for future action
and returned the crowd to a checklist by another route. The follow graph was fixed. Everyone existed once a day.
Inputs were cut in many places: the paper's sections were one line each, journals five lines,
posts 280 characters, and the evening talk three speakers.

The newspaper was the largest gap. On 2026-11-08 the board of Nvidia opened an inquiry into
reports that its chief executive had been the target of a foreign intelligence operation, and
its shares fell. Nothing in `crowd-v2`'s decisions, messages, searches or notes for that
day mentions Nvidia. The query generator wrote the day's searches from a few-shot prompt whose
first example was a Bitcoin day, and on most days its queries copied that example with the
date changed; no section covered equities, technology or company news. The paper pulled an
average of 360,008 characters of pages a day from 6.6 sources and distilled them into 2,760
characters: six lines.

= The society that replaced it (`crowd-v3`)

The diagnosis was not that the persona crowd lacked agency but that its people were thin and
static. Generative Agents and FinMem carry identity in memory and reflection
@park2023generative @yu2023finmem; TwinMarket gives each investor beliefs that move with
what they read and whom they hear @yang2025twinmarket; threshold and herding models make the
network, not the individual, the source of the collective outcome @granovetter1978threshold
@kirman1993ants. `crowd-v3` adds each of these to the persona crowd and removes the card.
@fig-arch compares the two.

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig5_architecture.svg", width: 100%),
  caption: [What a person is made of, in the persona crowd and in the written lives.],
) <fig-arch>

== Lives instead of cards

Each of the 38 people has a written life: a first-person story of 2,255 to 3,336 words
(median 2,557; 100,257 in all), a file of life facts (age, job, city, household, social role,
day plan, media diet, habits) and a voice file that says how they post and how they write for
themselves. The lives were written in-session and cross-checked for shared facts: a circle of
cautious savers met in a newspaper readers' forum; a panic seller and a FOMO trader are cousins
from one Lagos family; a methodical investor founded the macro group three others later joined. A person with a written life gets
no archetype text, type label, thresholds or summary in the prompt; the whole story and every
life fact go in. The archetype remains in the record for scoring and nowhere else. The ledger's
reflexes still run in code from the person's configuration, because a stop is a mechanism, not a
decision.

== Memory in layers

The journal is never shortened or deleted. The prompt gets the last 14 days of the person's
own journal lines, their last eight weekly notes and every monthly note; older days open
through a notebook tool. On Sunday each person writes a weekly note about how the week felt,
not rules; at the end of a month, a monthly note. The society has its own memory: the analyst
writes a line on notable days (a cascade, a stop cluster, a round trip), and the last 30 days of
those events reach every prompt as the talk of the town. Over the backfill the people wrote 173
weekly and 38 monthly notes; the society kept 20 events and one month summary; the notebook was
opened 115 times.

== A network that can change

Relations live in an append-only ledger. A person may follow or unfollow someone whose words
they saw that day, never themselves, with a seven-day cooldown on the same pair, and someone
offline cannot change their follows. Everyone who is awake takes part in the evening talk,
and the posts a person sees are ranked from the whole feed, not capped.

== Wake-ups: a choice model and a language model

People now exist between closes. Twice a day, at 08:00 and 16:00 UTC, each person's own day
plan, read in their own time zone, says what they are doing. A decision model, Jev (TypeSafe's
System One, reached through OpenRouter), is given that state, the hour's price, the person's
wallet and their day so far, and returns probabilities for three questions: does she look at
the market, what is her mood, what does she do (nothing, check the price, read the news,
search, post, message a friend). A draw seeded by population, person, day and slot picks from
those probabilities, so a re-run reproduces the day. A language model is called only when
words are needed: a note, a post, a direct message, a follow with its reason. Money does not
move at a wake-up; the notes and posts are read at the close. @fig-day shows a day.

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig6_day.svg", width: 100%),
  caption: [One `crowd-v3` day in UTC. Wake-ups are words only; money moves at the close.],
) <fig-day>

The same split decides one more thing at the close: before the decision, Jev is asked whether
the person opened the paper today, with their life, day plan, media diet and wallet as state.
Someone who did not sees no pages, front page included, and can still open any section with a
tool.

== The runtime, and what we stopped checking

Every person's call is a PydanticAI agent with the person's own tools; the provider model is
Claude Haiku with DeepSeek Flash as a fallback when Claude cannot answer after one retry. The
long system prompt (life, facts, memories, voice) is cached: on a real `crowd-v3` prompt of
7,895 tokens, 7,891 came from the cache and the call's cost fell from \$0.00098 to \$0.00027.

Two decisions of the owner shaped the prompts. Nothing a prompt reads is cut, capped or
word-limited without the owner's consent, and never for cost; every such limit found in the
code (story lengths, the paper's one-line rule, journal and post lengths, tool budgets, the
number of follows and speakers) was removed. And nothing a person says is checked: the
instruction "never invent a number" stays in every prompt, but the validator no longer turns
an unsupported quote into a HOLD. Hallucination is measured afterwards, in evaluation, not
suppressed at the source, so that what the record shows is what the person did.

== A newspaper that is not about one coin

The paper was rebuilt around the failure of 11-08 (@fig-paper). A global edition is made once a
day and shared by every coin: two discovery searches with fixed, coin-free queries feed the
front page and an editor, a Haiku agent with a typed answer, who reads those pages and writes
one query per beat: the beat's standing subject plus the day's story in that area, named. A
coin's desk is made when that coin is first asked for that day: a desk editor reads the coin's
registry entry and the written front page and writes the desk's queries. Each search returns
about ten results with their full text where the provider has it, and every result is kept with
its date, or "date unknown". One Haiku writer per section reads only that section's pages and
writes it without a length limit, naming sources and dates.

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig7_paper.svg", width: 100%),
  caption: [The paper since 2026-11-09. Every search goes through Treg except Perplexity, which is
    called directly with a publication-date filter; a coin's paper makes at most 15 searches.],
) <fig-paper>

Every search goes through one gateway, Treg, across Tavily, TinyFish, Keenable, Exa and the X
scrapers; a failed search falls to the next provider. Perplexity is the exception: Treg's
catalog row for it accepts no date filter, so it returned pages from weeks or years before
the day, and it is called directly with a publication-date filter instead. A coin's paper,
global edition and desk together, makes at least 10 and at most 15 searches; the plan is 12
and the rest is room for fallbacks. A second coin on the same day adds only its desk.

The reading map changed with it. Every person reads the front page; every person reads at
least three sections in full (it was zero for some before); geopolitics, which no one had read
in full, is now read in full by the 11 cautious investors and the three whales.

A live preview for 2026-11-08, built in memory on 11-09, made 12 searches, all on the first
provider. The editor's equities query read "Nvidia CEO Jensen Huang foreign intelligence probe
shares fall AI stocks Nasdaq 100 selloff"; the front page led with it among a dozen stories, and
Nvidia appears 10 times in the paper. The nine sections ran to 58,191 characters, against 2,760
for the old paper of the same day, from 1,008,789 characters of pages.

= A 36-day backfill of `crowd-v3` <sec-backfill>

`crowd-v3` needed consecutive days of its own before it could go live, because memory and
relations are built from them. We therefore ran it over the same 36 days in one process: the
first 35 as replays on the stored inputs of those days, the last live. This record is
*artificial* in three ways. The people read the old six-line paper of each day, not the new
one. The wake-ups were run after the fact on the day's hourly prices. And the run knew nothing
it should not have, but it was not published before the outcome. It is the society's first
month of memory, not a track record, and we read it for mechanisms rather than for rates.

#figure(
  table(
    columns: (1fr, auto, auto),
    align: (left, right, right),
    rule,
    table.header([], [`crowd-v2` (live)], [`crowd-v3` (backfill)]),
    thin,
    [Verdicts bullish / bearish / neutral], [11 / 12 / 13], [8 / 5 / 23],
    [Right within the ±1% band (35 scored)], [9], [18],
    [Always-NEUTRAL on the same days], [21], [21],
    [Directional calls on the right side], [13 of 23], [8 of 13],
    [People trading per day (of 38)], [13.5], [7.8],
    [Orders in the window], [485], [280],
    [People who never traded], [1], [6],
    [Gross flow, share of equity per day], [2.65%], [1.13%],
    [Crowd equity at the end], [\$9.35M], [\$9.41M],
    [Model tokens in per person-day], [4,351], [15,528],
    [Fallback decisions], [9], [0],
    rule,
  ),
  caption: [The two crowds over the same 36 days. BTC −12.5%.],
) <tab-score>

== Quieter, and warming up

The written lives were quieter (@tab-score): 7.8 people traded a day against 13.5, six people
never traded, the three whales traded five times in 36 days, and 1,169 of 1,200 judged
decisions were at light conviction. Their reads were bearish 727 times and bullish 60, which
is what a falling market should do to people who remember. Twenty-three of the 36 verdicts were
neutral, and with fewer calls the band score rose to 18 of 35, three short of always-NEUTRAL.
Of its 13 directional calls, 8 were on the right side.

The quiet did not stay. Week by week the written lives placed 43%, 35%, 64%, 75% and 80% as
many orders as the live persona crowd, and the number of different people who traded rose from
17 to 24 while the persona crowd's stayed near 28 (@fig-weekly). The growth coincides with the
memory filling (weekly notes from the first Sunday, the first monthly note at the end of
October) and with the wake-ups. We do not claim it is caused by them; we note that it is the
pattern a person who is getting to know a market would show.

#figure(
  placement: top,
  scope: "parent",
  image("figures/fig2_weekly.svg", width: 100%),
  caption: [Orders per week (left; the label is `crowd-v3` as a share of `crowd-v2`) and the number
    of different people who traded that week (right). \*The first column is one day, 10-04.],
) <fig-weekly>

== A society forms

The 2,736 wake-ups produced 832 looks at the market, 135 posts, 34 direct messages and 14
follows. Six of the 14 follows went to one person, a chemistry teacher in the cautious circle
who posts regulatory items with their dates and sources; the reasons people gave were about
her method ("she is the one who taught me to write the date instead of a reason"). Two went to
the methodical investor who posts exchange-flow sources and says when they do not reconcile
(@fig-network). A reputation for checking things formed without being programmed. Before the
wake-ups, the same society made no follow change in 35 days at the close alone.

#figure(
  image("figures/fig4_network.svg", width: 92%),
  caption: [Every follow formed in the backfill (14), coloured by archetype; node size grows
    with followers.],
) <fig-network>

Moods followed the tape: calm 1,140, restless 705, anxious 636, low 205, hopeful 31 and
excited 19. The evening talk carried 788 group messages, against 395 when only three people spoke.

== Imitation, by name

The society memory of 11-07 reads: "On a flat day at \$75,753.95, FOMO-03 posted 'in light' and
seven others copied: FOMO-01, FOMO-02, FOMO-05, FOMO-06, FOMO-07, FOMO-09 and PANIC-03 all bought
small. Most of them had called the day bearish or unclear." Seven people whose own read was
bearish or unclear bought because one person they watch did. This is the kind of event the
product exists to explain, and the record now holds it with names, reads and prices. Before the
5.55% fall after 11-04 the written lives were neutral but ten of them bought; the next day's
event reads: "nine stops fired at \$75,965.50. PANIC-03 and SPEC-04 had bought at \$80,428.30 the
day before and were stopped out a day later at a 5.55% loss."

== Agency, measured the old way

The frozen rule table reproduces 80.4% of `crowd-v3`'s decisions, more than `crowd-v2`'s 61.8%.
This is not a return of the checklist. The table says HOLD in a falling market and so do quiet
people; on the days anyone acted, cohorts were unanimous once in 116 (@fig-unanimity). A
match share mixes agreement on HOLD with agreement on trades, and a quieter crowd scores higher
on it. The measure the second report proposed needs a version that conditions on the days the
rules and the people could disagree; we leave that to the next report.

= Cost and time of a live day

Because the backfill ran in one process, its timings are not a live day's. We therefore ran one
full `crowd-v3` day on a coin the crowd had never traded, SOL, for 2026-11-08: prices, two
wake-ups, the new paper (global edition and SOL desk), sentiment and the close, with prompt
caching on and every row written, then deleted (@tab-cost).

#figure(
  table(
    columns: (1fr, auto, auto),
    align: (left, right, right),
    rule,
    table.header([Step], [Seconds], [US\$]),
    thin,
    [Prices], [5.0], [0.000],
    [Wake-up 08:00 (38 people)], [22.9], [0.017],
    [Wake-up 16:00 (38 people)], [20.8], [0.008],
    [Paper: global edition + desk, 12 searches], [72.6], [0.098],
    [Sentiment (Sonnet, the whole paper)], [9.7], [0.062],
    [Close: 38 people, talk, analyst], [83.7], [0.193],
    thin,
    [*Total*], [*214.7*], [*0.377*],
    rule,
  ),
  caption: [One live `crowd-v3` day on SOLUSDT. The paper: editors \$0.009, writers \$0.056,
    paid searches \$0.033; Tavily and TinyFish run on the project's own plans.],
) <tab-cost>

A coin costs about \$11 a month. A second coin on the same day shares the global edition and
adds its desk, sentiment, close and wake-ups, about \$0.30. Sentiment cost four times what it did
because the paper it reads is twenty times longer; the close, on a first day with no memory, cost
more than the backfill's average of \$0.14.

= Lessons

+ *A checklist is not removed by removing the list.* Beliefs written as rules, thresholds in the
  prompt and a type label bring it back; the person has to be described as a life, not a
  policy.
+ *Identity lives in memory and relations.* A person who remembers last week and whose follows
  can change behaves differently in week five than in week one; a card does not.
+ *Use a choice model for choices and a language model for words.* Probabilities with a seeded
  draw are cheap, reproducible and auditable; words are needed only some of the time.
+ *Few-shot examples are copied.* An example with real content becomes the answer; show the
  form with placeholders.
+ *Cuts are decisions.* Every limit on what a prompt reads removes something that might have
  changed a decision; make each one an explicit choice, never a default.
+ *Match shares mix silence with agreement.* An agency audit has to condition on the days on
  which the person could have disagreed with the rules.
+ *Label artificial records.* A backfill is how a society gets its first month; it is not a
  track record, and the report has to say so on every figure.

= Limitations

The persona crowd's 36 days are one asset in one falling regime; its directional record cannot
support a rate. The written lives' 36 days are a backfill: 35 replays over the old paper, with
wake-ups run after the fact, so their verdicts are not out-of-sample and their warming-up may
partly reflect the replay. The two crowds share the price path, so their comparison isolates
the people, not the market. The rule-table audit was written for the checklist crowd and its
match share is confounded by HOLD. The life-mode test (33 of 93 against 1 of 94) and the
cache measurement come from the session record. With checking removed, unsupported numbers in
journals and posts are not measured here. The new paper has run once, as a preview, and the
SOL day once.

= Where we are now

`crowd-v3` became the daily crowd on 2026-11-09 (repository main, a591324): the wake-ups run at
08:17 and 16:17 UTC and the close at 00:17 UTC, each through a scheduled workflow, and the
public site serves the written lives and prints the paper as a global edition and a coin desk.
`crowd-v1` and `crowd-v2` stay stored and scored. The next report's questions are the ones this
record raises: whether imitation cascades precede the large moves; whether the follow graph
concentrates; whether a person's monthly note changes what she does the next month; and an agency
audit conditioned on the days that could disagree. A research agent, Kirke, will read the record
and write daily, weekly and monthly reports from it. The scoring rule and the always-NEUTRAL
baseline stay printed beside every result, and the directional record will be read again after
one to two years of live days.

#v(0.5em)
#text(size: 7.6pt, fill: rgb("#52514e"))[*Reproducibility.* Every figure and number is produced by
`docs/paper/v3/figures/make_figures.py` from production rows (`crowd_runs`, `persona_days`,
`crowd_run_audits`, `persona_messages`, `persona_tool_calls`, `persona_wakes`,
`persona_relations`, `person_memories`, `society_memories`, `personas`, `daily_newspapers`,
`prices`), written to `metrics.json`; the paper preview and the SOL day are kept beside it as the
two JSON files they were measured into.]

#bibliography("refs.bib", style: "ieee")
