# A life for each person: exit, arrival, promotion and bounded change

**Date:** 2026-10-08 · **Status:** research note, nothing agreed, no code changed. It
extends Layer C of the [2026-09-18 heterogeneity note](2026-09-18-crowd-heterogeneity.md),
which plan 019 §3 names as "the natural plan 020". `btc-v2` stays frozen for its
60–90-day measurement window (see the [Eye and tension note](2026-10-08-eye-and-tension-parked.md));
anything here would run as a separate population beside it, never as a change to it.
**Question from the owner:** do the people run out of money, and what happens to them
then? Should people who cannot take the strain leave and be replaced by new ones;
should those who do well move up; should they grow over time, with their prompts and
character material moved to the database so they can update themselves; should an
outside eye, a career coach, steer them? Is this making the project too big?

**Short answer:** it is not too big; it is the most natural next step and probably the
most interesting research direction the crowd has. But the idea has four parts with
very different risks, and one of them (people rewriting their own prompts) collides
with an invariant the repository keeps for good reasons.

---

## 1. What happens today (btc-v2, read 2026-10-08)

- **Money erodes, it rarely hits zero.** The ledger caps each buy at a share of the
  remaining cash (`max_buy_pct_cash` per archetype, 10–90%). FOMO-06 spent 60% of its
  cash on four consecutive days: 42.1k → 24.1k → 13.8k → 7.9k → 4.5k. Below
  `MIN_ORDER_USD` (5 dollars) a BUY decision becomes a HOLD. In September the nine
  btc-v1 FOMO traders froze exactly this way (paper v2, the freeze section).
- **Plan 019 stage 2 made money circulate.** Scheduled deposits refill cash; stops,
  profit targets and rebalancing bands turn positions back into cash. So a wallet can
  now recover, but nothing else about the person changes.
- **Nobody leaves, nobody arrives, nobody moves up.** However deep the loss, the person
  stays at the table. On 10-07, FOMO-08 held 2% of equity in cash and FOMO-02 and
  FOMO-06 8%; 29 of 38 people had mood `burned` after three red days.
- **Memory exists and is deliberately limited.** Sunday's `reflect` writes one to three
  beliefs, each kept only if it quotes a fact from the person's own ledger
  (`core/crowd/experience.py`, `beliefs_grounded`); a belief can never change caps,
  sizes or reflexes.
- **Identity is a folder.** `persona.yaml`, `card.md` and `voice.md` live in the
  repository and are synced into `personas`. `AGENTS.md`: "change a person by editing the
  folder in a reviewed diff, never by writing the row."

## 2. The four parts

### 2.1 Exit and arrival: yes, the most valuable part

Real retail that loses leaves; rallies bring new late buyers. This is the core of the
adaptive-markets view (Lo) and of the market-ecology simulations (Santa Fe artificial
stock market; Farmer). The 09-18 note already specified it as arithmetic: *ruined*
below 40% of initial equity, *bored* after `patience_days` of inaction while lagging
buy-and-hold, *retired* after a large realised gain; births when the market invites
them (a 7-day rise above +8% mints FOMO traders with fresh cash, entering at the top).

Two additions from this discussion:

- **A capitulation exit beside ruin.** Not only "money gone" but "cannot take it any
  more": drawdown beyond the person's own `loss_tolerance_pct` for N consecutive days
  with mood `burned`. The person sells into the close and leaves; the exit is an event
  row with its reason, and it is flow on the day it happens (a real capitulation is).
- **Births from a reviewed waiting room.** To keep the reviewed-diff rule, newcomers
  are not generated on the fly. A pool of folders is written in advance
  (`personas-onboard` already drafts `card.md` / `voice.md`), reviewed, committed, and
  the arithmetic only decides *who* enters *when*. Identity stays reviewed; timing is
  the market's.

**Bonus, and the reason to do it:** the composition of the crowd becomes a series in
its own right. A rising FOMO share after a rally, a wave of capitulation exits after a
fall, a shrinking crowd in a long chop: composition is a cycle indicator, and it joins
the tension idea of the Eye note (a market that has just recruited many late buyers at
one entry carries more tension than one that has not).

### 2.2 Promotion: yes, if it rewards discipline rather than luck

Twenty days of profit is noise; a winning FOMO trader is usually a lucky one.
Promotion should follow rules, not P&L alone: survived 60 traded days, kept to their
own stops, positive realised gains net of deposits. And promotion should change
*reach*, not the prompt: a promoted person's posts reach more followers. Influencers
then emerge from the record, the follow graph evolves the way real ones do, and the
effect is measurable (do followers of a promoted person trade like them the next day,
and did it help them).

### 2.3 People rewriting their own prompts: the risky part

Moving the prompts and character material into the database and letting each person
update them has three costs:

1. **Convergence.** Models editing their own text drift toward the same balanced,
   sensible voice. That is the "36 people behave as one" problem plans 018 and 019
   spent two stages removing.
2. **No audit.** Nobody can say afterwards why a person changed, or whether a change
   was earned by the ledger or invented by the model.
3. **No reproducibility.** Replays and the append-only record stop meaning anything if
   the person who decided on a stored day no longer exists in any file.

The middle road keeps identity immutable and versioned, and lets *life* change in an
append-only layer:

- **Bounded trait drift, computed, not written by a model.** A small set of traits
  declared mutable in the yaml (`loss_tolerance_pct`, stop distance, `max_buy_pct`,
  `patience_days`) drift within declared bounds from the person's own ledger: two
  stop-outs tighten tolerance, a run of profitable trims loosens it. This is the
  experience effect of Malmendier & Nagel (2011), it is arithmetic in `core/crowd/`
  (rule 11 holds: no model call), and the daily numbers still never depend on a model.
- **A `persona_revisions` table**, append-only like `persona_beliefs`: every drift step
  with its date, old value, new value and the ledger facts that caused it. "What was
  this person on 11-14" is always answerable.
- **Text changes stay proposals.** If a person's `reflect` produces something that
  should change the card or the voice, it is written as a draft into the folder and
  goes through a reviewed diff, like `personas-onboard` drafts do today.

The source of truth for identity stays in the repository; the database holds the life
(state, beliefs, revisions, exits and births). That is how it already works for state
and beliefs; this extends it.

### 2.4 A career coach: invert it

A coach above everyone gives everyone the same advice, which builds herding into the
design. Real crowds do have coaches and gurus, but inside the market. Make the coach a
person in the social graph: a `guru` persona with a voice, a following, and posts that
some people read and others ignore. Its followers' results then measure guru
influence, which is a question worth asking of real markets too.

## 3. How it would be run, when it is run

- **A separate population (`btc-v3`), beside `btc-v2`, not instead of it.** Same paper,
  same prices, same day; btc-v2 is the control without a lifecycle. Cost is a few
  cents a day per population.
- **Order:** exits and arrivals first (arithmetic only, measurable alone), then bounded
  drift with the revisions table, then promotion through reach, then the guru. One
  layer at a time, each with its own measured question.
- **Questions to answer:** does the lifecycle population resemble a real market more
  (stylized facts through `core/analytics`, the `metrics` drift score); does its
  composition series lead the tension index or large moves; do cohorts stay
  heterogeneous (the agency and unanimity audits must not regress); does any model-free
  replay still reproduce the stored day exactly.
- **Invariants kept:** append-only records, every order through the ledger, no model on
  the verdict, identity changed only by reviewed diff, nullable statistics stay `None`.

## 4. Open questions for the owner

- Ruined and capitulated money: does it leave the market for good, as in the 09-18
  proposal, or is part of it recycled into newcomers so the crowd's size stays bounded?
- How large may the crowd grow? 38 is a starting size; 50–60 is fine on cost, beyond
  that the site and the mail need a different presentation.
- Should exits and births be visible on the site as events (a person's last day, a
  newcomer's first), which is also a strong story for readers?
- Is the guru one person, or a small set with opposite views?

*For informational purposes only. Not financial advice.*
