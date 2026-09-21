# Why 11 cautious people sold the same 15% — and how to make the crowd a population

**Date:** 2026-09-18 · **Status:** research note and proposal, no code changed, nothing agreed yet. If the owner adopts a direction from §5–§7 it becomes `plans/018-*.md`.
**Question from the owner:** on the site, every person of one archetype gave the same
decision today. Why mint 11 cautious investors if they behave as one? How do we make
personalities produce different behaviour, let people err, and let the population
change over time (some leave, some are born, some learn)? Zodiac signs / moon phase
were floated as an example of a per-person source of difference; how much any such
source should move a decision is itself an open question.

---

## 1. The evidence (stored rows, population `btc-v1`, live days only)

| Day | Cohorts | Cohorts unanimous in action | Cohorts unanimous in trigger | Heads |
| :--- | :--- | :--- | :--- | :--- |
| 2026-09-17 | 6 | **6 / 6** | 6 / 6 | 36 |
| 2026-09-18 | 6 | **6 / 6** | 6 / 6 | 36 |

2026-09-18 in detail (action / trigger / size):

| Cohort | n | What every member did | Models involved |
| :--- | :--- | :--- | :--- |
| cautious_investor | 11 | SELL / risk_alarm_trim / **15.0** (11 of 11) | gpt-5-mini, gpt-5-nano, gpt-oss-120b, gpt-oss-20b |
| fomo_trader | 9 | BUY / momentum_chase / 70–80 | all four |
| speculator | 5 | BUY / breakout / 70 (4 of 5), 80 | all four |
| methodical_investor | 7 | HOLD / none | all four |
| panic_seller | 3 | HOLD / none | three |
| whale_accumulator | 1 | HOLD / none | gpt-5-mini |

Two things stand out beyond "same action":

- **The size collapsed onto the worked example.** The cautious SELL example in the
  prompt says `size_pct: 15`; all 11 wrote 15.0. The FOMO example says 75; the cohort
  wrote 70–80. The speculator example says 70; four of five wrote 70. Four different
  model families agree, so this is the prompt, not a model quirk.
- **The journals are eleven paraphrases of one sentence.** Every cautious journal
  cites "Fed −0.65 and volatility 6.38%" — the two numbers in the trigger. The
  backstory ("farmer, distrusts hype", "two kids, only invests what she can forget
  about") appears in none of them.

So the population currently has **six behaviours, not thirty-six**. The 30 extra LLM
calls per day (~$0.02) buy nothing but wallet arithmetic on different balances.

## 2. Why — four mechanisms, all in our own design

Plan 015 fixed a real problem (models hallucinating triggers) by making triggers
mechanical. The cure is what removed the people.

1. **Triggers are predicates on shared inputs.** `market.*` and `sentiment.*` are
   identical for all 36 people. Of the 21 trigger conditions across six prompts, only
   four reference a per-person field (`me.loss_tolerance_pct`, and only when
   underwater). `patience_days`, `leverage`, `mood`, `days_in_position`, reading
   depth, wealth and the backstory enter **no** trigger. A cautious person's
   `risk_alarm_trim` fires at `fed < −0.3 AND volatility > 4` for everyone, so on a
   day with fed −0.65 and vol 6.38 the whole cohort fires by construction.
2. **One threshold per archetype.** Real cautious investors do not share a single
   volatility number at which they flinch. Granovetter's threshold model (1978) is the
   classic result: collective behaviour depends on the *distribution* of individual
   thresholds, and a population with one threshold is a step function — nobody or
   everybody.
3. **Worked examples anchor the size.** Three examples per archetype were added so
   models size honestly; they now define the size. Persona collapse onto the modal
   answer is the documented default of LLM populations (see §3), and we handed the
   models a mode.
4. **Everyone looks every day at the same instant.** Every person receives every
   day's input and must answer. There is no attention model: no one skips a day, no
   one reads yesterday's paper late, no one sees a different slice of the same
   section. Barber & Odean (2008) show retail trading is attention-driven; our
   personas have perfect, uniform attention.

A fifth, structural: **nothing about a person changes with experience.** Traits are
minted once. A person who lost 30% has the same thresholds as on day one. Nobody can
leave and nobody can arrive. The wallet carries state; the *person* does not.

## 3. What the literature says (verified 2026-09-18)

**LLM populations collapse to the mode unless something structural stops them.**
Recent work names the exact failure: agents given distinct profiles converge into a
narrow behavioural mode ("persona collapse"), with inter-response similarity of 0.8–0.9
even at high temperature, and the "artificial hivemind" effect that pulls open
questions toward one consensus answer. Prompted diversity (a richer backstory) does
not fix it; what helps is *structural* diversity: different information, different
numeric parameters, different histories, segmentation of the population into groups
that see different things.
Sources: [The Chameleon's Limit — persona collapse](https://arxiv.org/html/2604.24698v1),
[Beyond the Hivemind](https://arxiv.org/abs/2608.02618),
[Restoring Heterogeneity in LLM-based Social Simulation](https://arxiv.org/html/2604.06663v1),
[Distribution-First Population Simulation](https://arxiv.org/html/2607.18310v1),
[ChatGPT is not A Man but Das Man](https://arxiv.org/pdf/2507.02919),
[Integrating LLM in Agent-Based Social Simulation](https://arxiv.org/pdf/2507.19364).
*Implication for us:* the backstory field was never going to do it. Difference has to
be in numbers the person carries and in what they see.

**LLM market ABMs that work split the decision.** The two credible designs both keep
the LLM for *interpretation* and the rules for *mechanics*: FCLAgent lets the LLM
decide buy/sell from the person's situation while price and volume follow rule-based
formulas, and reproduces path-dependent loss-aversion reference points that fixed
rules cannot; Lopez-Lira's simulated market gives heterogeneous LLM agents varied
strategies, information sets and endowments and gets price discovery, bubbles and
underreaction. Neither asks the model for a size.
Sources: [Agent-Based Simulation of a Financial Market with LLMs (FCLAgent)](https://arxiv.org/abs/2510.12189),
[Can Large Language Models Trade?](https://arxiv.org/abs/2504.10789),
[Behavioral Consistency Validation for LLM Agents](https://arxiv.org/pdf/2602.07023),
[ABM in financial markets: frameworks, validation](https://www.aimspress.com/article/doi/10.3934/nhm.2026043?viewType=HTML).
*Implication:* our split (LLM → order, ledger → fill) is right; we should move the
size and the thresholds to the person's numbers too, and leave the LLM the reading.

**Population dynamics is 25-year-old, cheap, arithmetic ABM.** Farmer's market
ecology (2000) treats strategies as species whose "abundance" is the wealth they hold;
Scholl, Calinescu & Farmer (2021) show the returns of value, trend and noise traders
are strongly *density dependent* — a style earns less as more money crowds into it —
and that wealth flowing between species is what produces excess volatility and
mispricing. Entry, exit and re-weighting by realised P&L is the standard mechanism.
Sources: [Market force, ecology and evolution](https://multiagent.martinsewell.com/Farm00.pdf),
[How Market Ecology Explains Market Malfunction](https://arxiv.org/pdf/2009.09454),
[Evolution in pecunia (PNAS)](https://www.pnas.org/doi/10.1073/pnas.2016514118),
[Towards Evology](https://arxiv.org/pdf/2302.01216).
*Implication:* "some leave, new ones are born" is not an exaggeration. It is the
part of the proposal with the strongest precedent, and it needs zero LLM calls.

**Moon phases and zodiac, honestly.** Dichev & Janes (2003) and Yuan, Zheng & Zhu
(2006) report lower equity returns around full moons across dozens of markets, a few
percent annualised — a small, contested mood effect, not a behavioural driver, and
never measured on individuals. For zodiac signs there is no evidence of any effect on
trading behaviour; the "financial astrology" literature is cultural, not empirical.
Sources: [Dichev & Janes](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=281665),
[Yuan, Zheng & Zhu](https://personal.lse.ac.uk/yuan/papers/lunar.pdf),
[further international evidence](https://www.sciencedirect.com/science/article/abs/pii/S0927539810000800),
[a test of investing using astrology (Junkus)](https://jfi-aof.org/index.php/jfi/article/download/2622/2160/8052).
*Implication:* a zodiac sign would work only as a *label* for a random trait vector;
the label adds nothing the vector does not, and it would cost us credibility in the
paper. Moon phase could be one small, disclosed, switchable mood modulator if we ever
want a calendar effect; it should not be the source of person-to-person difference.
Person-level difference should come from things behavioural finance has actually
measured: loss aversion, risk tolerance, attention, disposition effect, sensation
seeking, experience (Odean 1998; Barber & Odean 2008; Grinblatt & Keloharju 2009).

## 4. What "a person" has to carry for 36 to be 36

The minimum set, all numbers, all drawn once per person from the archetype's range,
all stored in `personas.traits` and all read by either the arithmetic or the prompt:

| Trait | Used by | Today |
| :--- | :--- | :--- |
| `loss_tolerance_pct` | drawdown / stop triggers | exists, used only when underwater |
| **`flinch_pct`** — the 24h drop that counts as "a red day" for *this* person | panic, FOMO capitulation, whale quiet_accumulation | fixed −2.5 / −2 for everyone |
| **`vol_alarm`** — the volatility above which *this* person feels risk | cautious risk_alarm_trim, calm_macro_add | fixed 4 for everyone |
| **`sentiment_bar`** — how negative fed/politics must read before it counts | cautious, methodical thesis_break, whale panic/euphoria | fixed −0.3 / +0.4 |
| **`momentum_bar`** — the 24h rise that counts as a breakout / chase | FOMO, speculator, panic relief_rebuy | fixed +3 / +2 |
| **`size_pct` own range** — "when I act, I act with about this much" | the ledger, not the model | model copies the example |
| **`attention_p`** — probability the person looks at the market today | whether a call is made at all | 1.0 for everyone |
| **`latency_days`** — how many days behind the paper they read | which day's `my_pages` they get | 0 for everyone |
| `patience_days` | how many quiet days before boredom | exists, unused |
| **`experience`** — days traded, realised P&L record, thresholds drifted by it | trait drift (§6) | none |

The rule that makes this work: **a trigger compares the shared input against the
person's own number**, e.g. `market.volatility > me.vol_alarm` instead of `> 4`. The
prompt stays mechanical (plan 015's gain is kept), but the step function becomes a
distribution. Thresholds are drawn from ranges wide enough that on a day like
2026-09-18 (vol 6.38) perhaps 7 of 11 cautious people trim and 4 sit, and the four
have a reason the record can show: their alarm is at 7.

## 5. Proposal — three layers, in the order to build and measure them

Each layer is separately switchable so its effect can be measured by replay (§8).

### Layer A — Heterogeneous thresholds and own size (arithmetic + prompt text)

- Every fixed number in a trigger becomes `me.<trait>`, drawn once per person.
- Size is no longer requested from the model as a free number. The model returns the
  trigger and a coarse *conviction* (`light / normal / heavy`); the ledger maps it to
  the person's own size range (e.g. cautious trim: light 5–8%, normal 8–15%, heavy
  15–25% of that person's `max_sell`). Worked examples show conviction, not a
  percentage, so there is no number to copy.
- Cost: unchanged. This alone is expected to break unanimity on most days; it is the
  cheapest experiment and should go first.

### Layer B — Attention, latency and a personal social network (arithmetic)

- **Attention:** each day a person looks with probability `attention_p` (FOMO ~0.95,
  cautious ~0.5, methodical ~0.3 with a weekly review day, whale 1.0). A person who
  does not look makes no call and holds. This is realism *and* a cost cut: ~40% fewer
  persona calls.
- **Latency:** a slow reader gets `my_pages` from day D−1 or D−2 (the stored paper —
  no hindsight, it is old news, not future news).
- **Network instead of aggregate chatter:** `retail_chatter` today is a census of what
  all retail did. Replace it with a fixed random set of 3–6 *named* others per person
  (Kirman 1993 ants, small-world). A FOMO trader who follows two speculators and a
  panic seller sees a different feed from one who follows three FOMO traders.
  Herding then propagates through a graph and can be measured (who moved first,
  who followed), instead of being a shared number.
- **Mood modulation, optional:** a person's `mood` (already derived) shifts their
  thresholds for the day (`burned` → tighter flinch, `euphoric` → higher momentum
  bar for selling). Arithmetic; makes yesterday's loss change today's threshold.

### Layer C — Population dynamics (arithmetic, 0 LLM)

- **Exit (death):** equity below 40% of initial → *ruined*, leaves; `patience_days`
  of inactivity while underperforming buy-and-hold by > X% → *bored*, leaves;
  a person who realised a large gain may *retire* with probability p. Their last
  `persona_days` row says why. Their money is gone from the crowd (no
  redistribution: ruined money leaves the market, as it does).
- **Entry (birth):** new people are minted when the *market* invites them:
  a 7-day rise above +8% mints FOMO traders (endowed with fresh cash, entering at the
  top — the mechanism behind "retail arrives late"); a crash mints a few panic
  sellers' replacements only after a bounce. Births follow the archetype shares so
  the population drifts toward whatever the market is rewarding; that drift is
  itself a stored, reportable series (`population_size` by archetype over time).
- **Drift (experience):** every 20 traded days a person's thresholds move a little
  toward what would have served them: a cautious person whose trims were followed
  by rallies raises `vol_alarm`; a speculator stopped out three times tightens
  size. Bounded, slow, arithmetic, logged. No reinforcement learning, no fine-tuning —
  that is where the owner's "am I exaggerating?" would become a yes: it would
  cost real money and make the record unreproducible.
- The population table gains `born_on`, `left_on`, `left_reason`, `generation`; the
  code prefix keeps its number (CAUT-12 is born, CAUT-03 is gone). 36 becomes a
  starting size, not a constant; 50–60 is fine, the cost is linear.

## 6. What this does *not* change

Append-only record, `input_hash` per call, the ledger as the only source of money,
the analyst note that may not vote, HOLD as the default, replay at $0 for the
arithmetic layers, no backfilled papers, no accuracy claims. Layer A keeps the
mechanical-trigger evaluator: it just reads `me.*` when it checks a trigger.

## 7. The answer to "how much should a trait move the decision?"

It is not set by hand; it is set by the measurement in §8. The archetype ranges are
the prior; a range is right when the cohort's *aggregate* flow still reflects the
archetype (cautious people still mostly trim on alarm days) while its *dispersion*
looks like a population: some act, some sit, sizes spread. The number to tune is the
width of each range, and the check is the cohort unanimity rate over 30 replayed
days. A width that leaves cohorts unanimous is too narrow; one that makes cautious
people indistinguishable from methodical ones is too wide.

## 8. How to measure it (the experiment, before any commitment)

Replay the 33 stored days 2026-08-15 → 09-17 (papers stored, so no hindsight)
four times: baseline (today's prompts), +A, +A+B, +A+B+C. Each replay is
~36 calls × 33 days ≈ $0.80; the four runs cost under $4 and take an evening.

Report, per configuration:

| Metric | What it answers |
| :--- | :--- |
| Cohort unanimity rate (share of cohort-days with one action) | did the population appear? (today: 100%) |
| Within-cohort action entropy and size dispersion | how spread, not just "not unanimous" |
| Share of persona-days whose journal cites a `me.*` number or a named neighbour | is the person in the decision, or only the market? |
| Cohort P&L vs buy-and-hold, MM book P&L | did realism cost the record anything? |
| Gross flow / equity vs realised \|move\| | does dispersion carry information the unanimous version lacked? |
| Herding index by heads and by capital | after B, herding should be lower on quiet days and *higher* on shock days, not constant |
| (C only) population by archetype over time, exits by reason | does the ecology drift toward what the month rewarded? |

Decision rule: adopt a layer if it lowers unanimity below ~40% of cohort-days
without worsening cohort P&L against buy-and-hold beyond noise. If Layer A alone gets
there, B and C are still worth it for the population story, but they stop being
urgent.

## 9. Recommendation

Do Layer A first, as plan 018, and measure it before B and C. It changes ~40 lines of
prompt text and one trait-drawing function, costs nothing extra per day, and attacks
all four mechanisms in §2 at once. Do not add zodiac signs; put the same effort into
threshold ranges with a citation each. Treat Layer C as the *second* paper's subject:
"a population that changes composition with the market" is a stronger claim than
"36 prompts", and it is what makes the daily record a simulation of a crowd rather
than a survey of six archetypes.

*For informational purposes only. Not financial advice.*
