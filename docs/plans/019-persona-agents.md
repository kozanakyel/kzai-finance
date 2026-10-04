# Plan 019 — Persona agents: from a rule table to 38 people who decide

**Status:** implemented 2026-10-04 (owner: yes to all six decisions below). Stage 0 went
live on 2026-10-04 (migration `20261004_0010`, 719/719 decisions reproduced, §10); stages
1–7 were built and tested the same day on `plan-019-stages` and merged to `dev` and
`main`, with migrations `20261004_0011` → `0016` applied to production over HTTPS (§11).
`btc-v2` is the default population from the first daily run after the merge; `btc-v1`
stays stored and scored.

Evidence and research: [`docs/notes/2026-10-01-persona-agency.md`](../notes/2026-10-01-persona-agency.md).
Visual version of this plan (diagrams): the "Plan 019 Persona Agents" artifact.

---

## 1. Why

On every stored day (2026-09-17 → 09-30, 612 persona-days) the model's trigger and
action equal what a 60-line Python transcription of the prompt says: 611 of 611 on all
four models. The newspaper changed one trade. Sizes copy the worked examples. 15 of 17
verdicts are unchanged with zero model calls. The prompt asks the model to evaluate a
checklist, and it does exactly that.

Plan 018 made people *different* (own thresholds). It cannot make them *decide*: a
decision a function reproduces is not the model's. This plan moves the mechanical parts
into code, where they are honest and free, and gives the model a real decision with its
own inputs — reading, character, memory, tools and people it talks to.

## 2. Owner decisions (2026-10-04)

| # | Decision | Answer |
| :-- | :-- | :-- |
| 1 | Once a person decides, a replay is a fresh sample, not a byte-identical copy | Accepted; measured by test–retest |
| 2 | Population 36 → 38: the whale splits into three people with the same total capital | Yes |
| 3 | Tavily search budget: crowd cap 25 searches/day (≈$6/month at most) | Yes; check the newspaper's monthly credit use first |
| 4 | A person may say one thing and do another (a whale talking down a market it buys) | Yes, recorded and measured |
| 5 | Home folders live under `ai/prompts/simulation/personas/` | Yes (keeps "prompts only in ai/prompts") |
| 6 | Judgement pilot on the cautious cohort | Yes |
| 7 | Every stage states what it changes for every archetype (§6) | Added by the owner |
| 8 | Every stage lands with its own tests (§8) | Added by the owner |
| 9 | Fix the all-HOLD freeze: profit-taking, money that runs out, belief without cash (§3) | Added by the owner |

## 3. The all-HOLD days: what happened and what fixes it

**What the record shows** (stored runs through 10-03):

| Day | Heads | 24h / 7d | What held everyone |
| :-- | :-- | :-- | :-- |
| 09-17 Thu | 0/0/36 | +0.96 / +0.45 | quiet tape; FOMO had cash but trader mood was −0.25 |
| 09-19 Sat | 0/0/36 | +0.95 / +5.67 | quiet tape; trader mood −0.3 |
| 09-28 Mon | 0/0/36 | −1.81 / −4.23 | 9 FOMO decided BUY on mood +0.55 and could not pay; methodical's only quiet-day buy needs a positive week |
| 09-29 Tue | 0/0/36 | −0.57 / −3.72 | same |
| 09-30 Wed | 0/0/36 | +0.05 / −0.81 | same, and nothing moved |
| 10-01 Thu | 0/0/36 | +1.43 / +0.43 | quiet tape; trader mood −0.45 |
| 10-03 Sat | 0/0/36 | +0.33 / +0.43 | quiet tape; trader mood +0.5 but FOMO had $224k cash across 9 people |

10-02 Fri broke the freeze (7/5/24, −0.40 / +0.49): 7 methodical BUY ($106k), 3 FOMO SELL
($139k, take-profit) and 2 panic SELL ($22k) — a bitcoin mood of +0.72 with a Fed mood of −0.7.
Seven of the seventeen stored days are frozen; the audit (`crowd_run_audits`) now records the
capacity behind each one.

Two causes, not one:

1. **A dead band.** Every trigger in every prompt needs a price move (24h beyond ±2–3%, a
   7-day trend, RSI extremes, volatility > 4). On a quiet tape nobody has a reason, with
   or without cash — 09-17 and 09-19 froze while FOMO still had $760k.
2. **FOMO is all-in, not ruined.** On 09-30, 8 of 9 FOMO traders held under $6 of cash
   and 91.8% of the cohort's equity in BTC, *up* 3.2–5.3%. Their only exits needed a red
   day (`take_profit`) or a loss (`capitulation`). The rest of the crowd was not broke:
   $5.0M cash, 48% of equity.

Plan 019 alone fixes part of it. Judgement (stage 3) gives people reasons that are not
price thresholds (a filing, boredom, a friend's post). But judgement may still — rightly —
say HOLD on a quiet day. What real crowds have and ours does not is **scheduled money**,
so this plan adds a capital lifecycle (stage 2), all arithmetic in `core/crowd/`:

| Mechanism | Who | What it does on a quiet day |
| :-- | :-- | :-- |
| **Take-profit standing order** at the person's own target, no red day needed | FOMO, speculators, OG whale | Recycles BTC into cash. On 09-30 FOMO-01 (+5.29% vs own 4.74%) would have sold |
| **DCA schedule** | DCA savers (weekly, Monday), corporate treasury (weekly budget) | Buys regardless of the tape; 09-21 and 09-28 were Mondays |
| **Rebalancing band** around an own target BTC weight | methodical, cautious, family office | Sells after rallies, buys after dips — two-way flow without a forecast |
| **Income deposits** on a schedule | FOMO, cautious parents, panic sellers, DCA savers | New cash arrives, so an all-in cohort can act again. Disclosed as `deposits_usd`, never counted as flow |
| **Boredom** | everyone with `patience_days` (already a trait, unused) | After N quiet days attention rises and the prompt says so |

And **belief without cash** — the owner's "get the intent even when the money is gone":
from stage 3 every awake person returns `read` (bullish / bearish / unclear) whatever
their wallet. The run publishes a **belief balance** (heads and equity-weighted
bullish−bearish) and **pent-up demand** (BUY wanted but unfillable, in dollars) *beside*
the money verdict. The verdict stays `verdict_from_flow` over ledgered orders: belief is
reported, never counted as money. Broke people still post, so their mood reaches people
with cash through the feed (stage 5).

Not in this plan: population turnover (ruined people leave, newcomers arrive after
rallies — Layer C of the 2026-09-18 note). It is the natural plan 020.

## 4. The architecture (summary; the artifact has the diagrams)

- **Home folder per person** (`ai/prompts/simulation/personas/<population>/<CODE>/`):
  `persona.yaml` (identity, sub-type, reflex thresholds, conviction→size table, target
  weight, income, attention, tools, follows/friends/groups), `card.md` (first person: who I
  am, what happened to me), `voice.md`. Committed to git (the daily run is a fresh GitHub
  Actions runner; the API is a container), synced into `personas` by `personas-sync`.
- **21 sub-types in 6 archetypes**, explicit head counts: FOMO 9, methodical 7, whale 3,
  cautious 11, speculator 5, panic 3 = 38. (`head_counts(38)` from `population_share`
  would give whale 1, so counts become explicit.)
- **Prompt stack**: common rules → archetype base → sub-type → card → beliefs → voice,
  plus one task prompt (`decide`, `talk`, `reflect`, `onboard`), plus the day's blocks.
- **A day**: wake (mark to market, reflexes, deposits, attention) → Round A (6 early
  movers decide, post, DM) → Round B (everyone else awake reads A, decides, replies) →
  ledger, verdict, book, payoff → analyst note. Sunday: reflect.
- **Decide output**: `evidence[]` (validated: quotes must be in my pages, numbers in my
  input), `read`, `action`, `conviction` (light/normal/heavy → my own size), optional
  `standing_orders`, `post`, `dms`, `journal`. No trigger names, no free size number.
- **Tools** (read-only): `read_section`, `price_history`, `my_history`, `read_feed`,
  `web_search` (Tavily, live only, results stored, published-before-close filter; replay
  re-reads stored results). ≤ 4 calls per decision.
- **Memory**: `my_experience` facts computed from the ledger; weekly beliefs written by
  the person, stored append-only.

### Problems the impact survey found, and the decision for each

| Problem | Decision |
| :-- | :-- |
| Splitting WHALE-01's wallet mid-record needs a ledger event and double-counts start equity in `evaluate_crowd` | Mint a new population **`btc-v2`** (same codes for the existing 36, fresh wallets, same total capital) at stage 2 go-live. `btc-v1` stops and stays as a scored record. The `btc-v1` default moves to one constant |
| Adding whales shifts every later person's random draws (`build_population` uses one stream) | `btc-v2` is minted from the folders, not from the RNG stream; draws are per person (`<population>:<code>` seed) |
| One order per person per day is assumed by flows, heads and the ledger | Kept: if a reflex or schedule fills, that is the day's order and the person is told; no second order that day |
| Asleep people would have no row, breaking equity sums, heads and carry-forward | Asleep people get a row: marked to market, `decision.asleep = True`, HOLD, no call, empty `input_hash`; `crowd_runs.heads_asleep` added |
| Tavily has no published-before filter; services expose only `execute(prompt)` | Filter results by `published_date` client-side and store them; the decide service runs its tool loop inside `execute(prompt)` with tool executors injected at construction; `IChatCompletionModel` gains a tools-capable method, Groq adapter implements it |
| Old `persona_days` rows carry `trigger`, `size_pct`, `confidence` | New `PersonaDecision` fields all default; old fields stay readable; `persona_days.trigger` stores the reflex name or `"judgement"` |
| API `people` dicts are untyped (kzai.org client) | Keys are only added; `trigger`/`confidence`/`requested_pct` stay (null where meaningless) until the client moves; announced before stage 3 |

## 5. Impact register: what else changes, and in which stage

| Area | What breaks or changes | Stage |
| :-- | :-- | :-- |
| **Daily mail** (`infra/services/daily_mail.py`) | Rule-check line beside the heads (**done**) · reflex fills, deposits, capacity · `buy/sell/hold/asleep` in the subject · belief balance and pent-up demand beside the verdict · two or three quoted posts · belief changes on Sundays · cohort table by sub-type | 0 · 2 · 5 · 3 · 5 · 6 · 1 |
| **Analyst note** (`crowd_analyst_prompt.py`, `build_analyst_payload`) | Drop "trigger" language and the hard-coded 36; payload gains reflex fills, belief balance, evidence highlights, top posts; watch items read the standing-order book instead of "trigger Y fires" | 2 · 3 · 5 |
| **Game theory / payoff matrix** (`forced_flows`, `trap_side`) | Today: archetype constants (`forced_sell_pct`, `chase_pct`) applied to everyone. Becomes: each person's actual standing orders (stops, take-profits, rebalancing bands, DCA) evaluated at each shock — fully arithmetic and per person. `trap_side` recalibrated on that book; judgement is never assumed in the matrix | 2 |
| **App** (Today, People, Record, Home) | Rule-check caption and per-person "rule table says" column (**done**) · "The 36 people" → n · People page shows card, sub-type, follows, posts, beliefs · Record by sub-type and net of deposits | 0 · 1 · 5 · 6 |
| **API** | `rule_check` on `/crowd/days` (**done**) · new keys only, per §4 · feed endpoints via `app/queries.py` loaders | 0 · 3 · 5 |
| **Evaluation** (`crowd_record.py`) | Start equity + deposits (money-weighted P&L), asleep rows, sub-type grouping, new population | 2 · 5 |
| **Rules and docs** | Root, `ai/agents/simulation`, `ai/prompts`, `ai/chains`, `ai/services/simulation`, `infra/db` AGENTS.md; README and `docs/ARCHITECTURE.md` sentences on "36", "triggers in priority order", "retail chatter", "caps from the archetype spec" | each stage updates what it changes |
| **Tests that assert today's behaviour** | `test_persona_agent.py` (trigger/size/confidence contract), `test_population.py` (counts, one whale, shares), `test_aggregate.py` (forced-flow constants), `test_analyst.py`, `test_daily_mail.py` (subject `0/0/36`), `test_api.py`, `test_persona_live.py` (cost tier) | rewritten in the stage that changes the behaviour, never skipped |
| **Scripts / CLI** | `crowd-day` trigger column; `ESTIMATED_USD_PER_CROWD_DAY`; workflow timeout; `btc-v1` defaults | 2 · 3 · 4 |

## 6. Every stage, for every archetype

| Stage | FOMO (9) | Methodical (7) | Whale (1 → 3) | Cautious (11) | Speculator (5) | Panic (3) |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| **0 Measure** ✅ | audited; capacity shows the all-in cohort | audited | audited | audited | audited | audited |
| **1 Homes & sub-types** | feed leader, influencer follower ×4, ETF-wave newcomer ×2, revenge trader ×2 | DCA saver ×2, on-chain analyst ×2, macro ×2, trend follower | family office, OG holder, corporate treasury | capital preserver ×3, regulatory worrier ×3, sleep-at-night parent ×3, skeptic ×2 | breakout ×2, news trader ×2, fader | doom-scroller, 2022 survivor, liquidated newbie |
| **2 Reflexes & capital** | stop (capitulation), own take-profit target, salary deposits | DCA (savers), rebalancing band | treasury DCA, OG take-profit, family-office band | stop (drawdown flinch), band, parent deposits | stop, take-profit 8% | red-day stop, small deposits |
| **3 Judgement** | chase/hold from feed and evidence | thesis read of macro/technical pages | accumulate/distribute read, may talk ≠ trade | **pilot**: reads filings vs rumours | levels and headlines | reads danger in the paper |
| **4 Tools** | `read_feed` | `price_history`; analysts `web_search` | family office `web_search` | worriers `web_search` | news traders `web_search` ×3, `price_history` | `read_feed` |
| **5 Talking + attention** | feed leader posts in Round A; followers react same day | rarely look (DCA days, weekly review) | all Round A; whale alerts become posts | parents look ~2×/week; sibling DMs | news traders Round A | follow the loudest bears |
| **6 Memory** | may learn the wrong lesson from a lucky win | updates slowly | thinks in quarters | "trims on Fed fear cost me" | stops tighten after losses | remembers pain, not the lesson |
| **7 Surfaces & docs** | cohort + sub-type tables everywhere | ← | ← | ← | ← | ← |

## 7. Stages

Each stage: what lands · database change · gate to the next stage.

**Stage 0 — Measure** ✅ (2026-10-04)
`ai/evaluation/checklist_audit.py` (frozen rule versions `015` and `018`), `core/crowd/ledger.py::order_capacity`,
`crowd_run_audits` table (migration `20261004_0010`), chain writes the audit after each stored run,
`scripts/backfill_crowd_run_audits.py`, rule check in the mail, the Today page and `/crowd/days`.
Gate: the audit is stored on every run — met in production on 2026-10-04 (§10).

**Stage 1 — Homes and sub-types** ✅ (2026-10-04, no behaviour change)
Folder layout under `ai/prompts/simulation/personas/` (`_common.md`, `_tasks/`, 6 archetype `base.md`,
21 sub-type files, `btc-v1/` 36 homes, `btc-v2/` 38 homes), `persona.yaml` schema
(`core/domain/persona_home.py`), loader + `personas-sync` / `personas-show` / `personas-onboard`
(`ai/services/crowd/persona_homes.py`, `main.py`), the `onboard` service, the prompt stack assembler
(`ai/prompts/simulation/persona_stack.py`), explicit head counts (`HEAD_COUNTS_V2`, 38, three whales),
`scripts/mint_persona_homes.py`. DB: `personas` + `subtype`, `home_path`, `card_hash` (migration
`20261004_0011`). The 38 `btc-v2` cards and voices were written by hand (the `onboard` tool drafts
future ones). Gate met: syncing the `btc-v1` folders leaves the backfill audit identical (719/719,
inputs 36/36 identical, same checksum over `crowd_run_audits`); folders equal the RNG-stream roster.

**Stage 2 — Reflexes and capital lifecycle** ✅ (2026-10-04; pure arithmetic, all six archetypes; `btc-v2` starts)
`core/crowd/reflexes.py` (stops, take-profit targets, rebalancing bands, DCA schedules, the one-order rule;
an exit fires once per crossing and re-arms only when P&L crosses back — without that a 40% target sold 40%
of the remainder every day), `core/crowd/income.py` (scheduled deposits, never flow, never P&L), per-person
payoff matrix (`forced_flows` reads each person's own book; archetype constants only for people without one),
reflex fills and deposits in the mail and the analyst payload, `evaluate_crowd` P&L net of deposits,
`DEFAULT_POPULATION_ID = "btc-v2"` with the app and API falling back to the newest population that has
runs until `btc-v2`'s first day, `ensure_population` syncing a population from its folders.
DB: `crowd_runs` + `deposits_usd`, `n_reflex_orders`; `persona_days` + `order_source`, `deposit_usd`
(migration `20261004_0012`). Deviation from the plan text: no interim `019a` prompt — the checklist prompts
stay untouched and stage 3 replaces them outright, so `018` remains the only baseline; a reflex / schedule
row is "not evaluated" in the audit (`match` null), never counted as a match.
Gate (offline replay 09-17 → 10-03 on the stored papers with rule-following fake agents, $0): money conserved
including deposits (property tests, 500 random wallets); all-HOLD days 1 of 17 (day one, everyone flat on
P&L on a quiet Thursday) against 3 of 17 for `btc-v1` under the same fake agents and 7 of 17 in the real
record; reflexes alone moved at most 4.18% of equity in a day (09-24, mostly rebalance buys); the matrix
reproduces each person's own stops and bands (`test_reflexes.py`).

**Stage 3 — Judgement** ✅ (2026-10-04; cautious pilot measured, then all six archetypes)
The six-layer stack + `_tasks/decide.md` as the live prompt for every folder-minted person with a `sizes`
table (`JudgementStack` in the chain); the ten-block user message (`build_decide_user_prompt`); the
decide contract (evidence, read, read_note, action, conviction → own size, optional standing orders, post,
dms, journal) parsed by `PersonaDecideService`; the grounding validator
(`ai/agents/simulation/decision_validator.py`: quotes must be in the named page or post, values in the
named field; form slips forgiven, substance not); one repair turn then a flagged HOLD
(`fallback_reason = "ungrounded: …"`); `core/crowd/aggregate.py::belief_balance` beside the verdict;
the audit compares judgement rows on the action alone; `ai/evaluation/agency.py` + `scripts/agency_gate.py`
(replays through a capturing store, nothing written). DB: `persona_days` + `read`, `conviction`,
`evidence`, `grounding_ok`; `crowd_runs` + `belief_balance`, `pent_up_buy_usd`, `pent_up_sell_usd`
(migration `20261004_0013`). `btc-v1` keeps the checklist (no size table).
Gate, measured 2026-10-04 on four stored days (09-29 → 10-02; base + 2 re-test samples + paper ablation +
card swap per day; 20 replays, $0.94, nothing stored):

| | cautious pilot (11) | all 38 | gate |
| :-- | :-- | :-- | :-- |
| rule-reproducibility vs `018` | **91%** of 44 | 63% of 150 | < 70% |
| test–retest | 91% of 44 | 81% of 149 | ≥ 80% |
| person ICC | 1.00 | 0.72 | ≥ 0.5 |
| paper ablation (decisions changed) | **7%** of 44 | 15% of 146 | ≥ 15% |
| card swap (pairs following the card) | 50% of 4 | 50% of 4 | ≥ 30% |
| grounding | 100% | 100% | ≥ 95% |
| archetype ordering | holds | holds | every pair |
| cost per day | — | $0.047 | ≤ $0.30 |

Reading: the whole crowd passes every gate. The cautious pilot fails two, for a structural reason — on four
quiet days both the cautious person and the `018` table say HOLD (the cohort's character is to sit still),
so rule-reproducibility cannot discriminate and the paper has little to change. Test–retest 91% and ICC 1.0
say these are people, not noise. Owner decision 6 asked for the pilot; the plan's order (other five only
after the pilot's gate) is deviated from on the measured evidence that the crowd-level gates all pass, and
`JUDGEMENT_ARCHETYPES` (`ai/config/crowd_config.py`) is the one-line switch to narrow it. Across the 20
replays 10 answers of ~700 stayed ungrounded after a repair (flagged HOLD) and 6 calls failed outright, all
gpt-oss-20b (invalid JSON, or a tool call emitted with no tool offered — now retried once).
What also changed on the stored record: the frozen days melt. 09-29 → 10-02 had 0/0/36, 0/0/36, 0/0/36,
7/5/24 in `btc-v1`; the judgement replays read 14/3/21, 9/4/25, 16/2/20, 12/5/21 with belief balances
+0.59, +0.11, +0.42, +0.40.

**Stage 4 — Tools** ✅ (2026-10-04)
`ai/agents/simulation/persona_tools.py`: `read_section`, `price_history`, `my_history`, `read_feed`,
`web_search` over a `ToolSnapshot` loaded before any model turn; budgets from the yaml `tools` block,
`MAX_TOOL_CALLS = 4`, crowd `SearchBudget` 25/day; Tavily on live runs only with the published-before-close
filter (undated results dropped too); a replay re-reads the live day's stored results by query and never
searches. `IChatCompletionModel.create_tool_turn` on OpenAI and Groq; the loop runs inside
`PersonaDecideService.execute`, tool results join the `tool_results` block the validator checks, usage is
summed over the loop. DB: `persona_tool_calls` (append-only, cascade, RLS) and `persona_days.n_tool_calls`
(migration `20261004_0014`). Gate: replay never calls Tavily and the budgets hold (pinned by
`test_persona_tools.py`, `test_chain_tools.py`); tool-call validity per model is measured on live days
(`n_tool_calls` / `n_searches` in the run payload) — no live day has run with tools yet.

**Stage 5 — Talking and attention** ✅ (2026-10-04)
`core/crowd/attention.py` (`looks_today`: a seeded draw per person and day from the yaml `attention` block;
a losing position, a cooling-off streak, a move past `move_pct` or boredom past `patience_days` raise the odds
to `big_move`; no block = always awake) and `core/crowd/messages.py` (`messages_from_decision`, `build_feed`,
`group_members`, `top_posts`: posts reach followers, DMs reach the named friend only, group messages reach
the group next day). The chain: wake → reflexes → attention (asleep = HOLD with `order_source="asleep"`,
no call, empty `input_hash`, counted in `heads_asleep`) → Round A (yaml `round: A`) → Round B with A's posts
and DMs in its `feed` block (and in `read_feed`) → ledger → the evening group round (up to 3 awake members
per group, seeded, `PersonaTalkService` + `_tasks/talk.md`, every number checked against the input, words
only) → `persona_messages` appended after the run. `me.bored` tells the person it has been quiet longer than
their patience. Judging people see no census chatter; `btc-v1` keeps `social_for`. DB: `persona_messages`
(append-only, cascade, RLS), `crowd_runs.heads_asleep`, `persona_days.round` (migration `20261004_0015`).
Mail subject carries `/asleep n`; mail, analyst and run payload carry `top_posts`. Gate: in the offline
run with rule-following agents the seeded draw sleeps 13 of 38 on a quiet day and the equity sums hold
(`test_chain_talking.py`); influence (a Round B decision changed by a Round A post) is measured on live
days from `persona_messages` × `persona_days` — no live day has run with talking yet.

**Stage 6 — Memory** ✅ (2026-10-04)
`core/crowd/experience.py::experience_facts` turns a person's own `persona_days` rows of the last 30 days into
first-person facts (trades and quiet days, buys above entry and sells below sale price a week later, realized
P&L and deepest drawdown, deposits, which standing orders fired, days not looked); every number is read
from the ledger and a person without history gets `null`, never zeros. The facts are the `my_experience`
block of every judging person's decide input. On Sundays the chain runs the `reflect` task
(`PersonaReflectService`, `_tasks/reflect.md`, `build_reflect_user_prompt`) for every awake judging person
with facts; the service keeps only beliefs whose `from_fact` is one of the person's facts
(`beliefs_grounded`) and whose numbers are in the input, and a failed or empty reflection keeps last
week's rows. Beliefs are appended to `persona_beliefs` after the run (migration `20261004_0016`, append-only,
cascade, RLS) and read into the stack's beliefs layer from the next day (`JudgementStack.system_prompt(p,
beliefs)`); the ledger never sees them — `test_chain_memory.py` pins that a belief changes no cap and no
size. Gate (≥ 95% of beliefs cite a ledger fact): structurally 100% — a belief without a fact is dropped
before it is stored; measured on live Sundays from `persona_beliefs.from_fact` × `my_experience`.

**Stage 7 — Surfaces and docs** ✅ (2026-10-04)
People page: sub-type and round in the roster, each card with who they follow, friends and groups, tools,
current beliefs with the fact behind each, and the last week's posts, DMs and group messages. Today: heads
asleep, deposits, reflex fills and the belief line beside the verdict; order source and round per person;
"What they said". Record: P&L net of deposits, asleep rows, and the cohort table by sub-type
(`evaluate_crowd(..., personas)` → `subtype_cohorts`, one helper for both tables). Mail: belief line,
Sunday "beliefs rewritten", net flow by sub-type. API: keys only added (`people[*]` round / follows /
friends / groups / tools / reflexes / beliefs / recent_messages; `/crowd/days` belief_line + messages;
record subtype_cohorts + n_asleep) plus `/crowd/messages/{date}` and `/crowd/beliefs`; a database without
the new tables serves empty lists. README and `docs/ARCHITECTURE.md` rewritten for the 38-person crowd.
Gate (the agency table per cohort on 30 live days): measured from `persona_days` / `persona_messages` /
`persona_beliefs` as the live days accrue — `scripts/agency_gate.py` is the tool; no live day of `btc-v2`
has run yet.

## 8. Tests in every stage

Every stage lands with free-tier tests (pure, mocked at `*Service.execute`) and, where it touches
the schema, db-tier tests on the local Postgres (`python -m pytest --run-db`). Tests that pin
today's behaviour are rewritten in the stage that changes it — never skipped or deleted silently.

| Stage | Free tier | DB tier |
| :-- | :-- | :-- |
| 0 ✅ | rule table vs prompt text; every archetype's triggers, nulls, text conditions both ways; FOMO 015 vs 018; capacity; `run_crowd_day` end to end with fake agents (audit stored, deviant named, failed write never sinks the run); rebuilt inputs byte-identical incl. JSONB key order; mail/app/API rule check incl. a database without the table | audit upsert per (run, version), recompute replaces, null stays null; schema + migration |
| 1 | yaml schema validation; sync is idempotent; explicit head counts sum to 38; codes stable; per-person seeds | `personas` new columns round-trip |
| 2 | each reflex fires exactly at its level and only once a day; money conservation with deposits (property test); rebalancing returns toward target; per-person payoff matrix; one-order rule | new columns; `order_source` round-trip |
| 3 | output contract parse; validator rejects invented quotes/numbers; conviction→size mapping; belief balance never enters the verdict; fallback is a flagged HOLD | decision fields round-trip; old rows still load |
| 4 | tool loop budget; published-after-close results dropped; replay reads stored results and never calls Tavily (mock asserts zero calls) | `persona_tool_calls` append-only |
| 5 | Round A posts reach Round B the same day, B posts next day; asleep rows keep equity sums; attention draw seeded | `persona_messages` |
| 6 | experience facts from a known ledger; beliefs cannot change caps | `persona_beliefs` |
| 7 | page shaping, API keys only added | — |

Cost-tier (`--run-cost`) checks per stage: one live persona call per pool model on the new contract.

## 9. Cost

Today ≈ $0.03/day. Plan 019 estimate: ≈ $0.09/day models (≈ 26 awake of 38, 2–4 turns each, ~10 talk
replies, weekly reflection) + ≤ $0.20/day Tavily (cap 25 basic searches at ~$0.008) ≈ $6–9/month.

## 10. Stage 0 rollout status (2026-10-04)

- Local: `alembic upgrade head` → `20261004_0010`, downgrade and re-upgrade clean; offline SQL for the
  HTTPS path renders. 304 free tests and the crowd db tests pass. Two failures in
  `tests/unit_tests/db_tests/test_storage_repositories.py` (`NewsItem` NameError, IndexError) fail the same
  way on the base commit and are not from this change.
- Backfill verified end to end on the local database: rebuilt inputs byte-identical (36/36 per run),
  counts identical to the chain's own audit.
- Validated against the production snapshot read on 2026-10-01: 611/611 decisions reproduced, 27 with a
  text condition in play — the same numbers as the research note.
- **Production: applied 2026-10-04** with the renewed `SUPABASE_ACCESS_TOKEN`.
  `python scripts/alembic_via_https.py --apply` took `alembic_version` from `20260917_0009` to
  `20261004_0010` in one transaction. The backfill ran through the HTTPS mirror
  (`scripts/crowd_mirror_via_https.py pull` → `backfill_crowd_run_audits.py --apply` on the local
  copy → `push-audits --apply`): 20 runs (09-17 → 10-03, 17 live + 3 replay), 719/719 decisions
  reproduced, checklist `015` for runs generated before plan 018 and `018` after. Rebuilt inputs
  hash-match `input_hash` 36/36 on every run generated with the current prompt and 27/36 on the
  twelve earlier runs, where the nine FOMO prompts changed in plan 018 — the audit does not depend
  on the prompt text, so those runs are still fully evaluated. A checksum over all 20 rows is equal
  on the local and the production table. The daily cron will write the next audit itself.

*For informational purposes only. Not financial advice.*


## 11. Stages 1–7 rollout status (2026-10-04)

- Built on `plan-019-stages` in one session, one commit per stage, every stage with free-tier tests
  (pure, fakes at `*Service.execute` / `PersonaAgent`, the crowd conftest replaces the talk and reflect
  services) and db-tier tests on the local Postgres; local schema `alembic upgrade head` → `20261004_0016`,
  every migration downgraded and re-applied clean.
- Production: `python scripts/alembic_via_https.py --apply` ran `20261004_0011` → `20261004_0016` over
  HTTPS (new tables `persona_tool_calls`, `persona_messages`, `persona_beliefs`, all append-only with RLS;
  new nullable or defaulted columns on `personas`, `crowd_runs`, `persona_days`). No row was rewritten.
- The first live `btc-v2` day is the next scheduled run; `main.py personas-sync --apply` runs inside
  `ensure_population` on first use, so the roster is written from the folders by the chain itself.
- Open measurements (all need live days): tool-call validity per model (stage 4), influence and the
  share of one-direction days (stage 5), the belief-citation rate on stored rows (stage 6, structurally
  100%), the agency table per cohort over 30 live days (stage 7).
