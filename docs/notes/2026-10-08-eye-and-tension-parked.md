# The Eye and the tension accumulator: two hypotheses parked until the record is long enough

**Date:** 2026-10-08 · **Status:** observation note, nothing agreed, no code changed. The
daily pipeline stays frozen as it is; revisit when `btc-v2` has 60–90 live days
(roughly 2026-12 to 2027-01). If the owner adopts either direction then, it becomes a
`plans/0NN-*.md`.
**Question from the owner:** can an agent above the crowd (the "Eye") read everything
the record holds, the people, the market maker, the payoff matrix, the paper, and
forecast the next days? And does the crowd's positioning *accumulate* something, a
tension, before a large move or a regime change? Both were explored in one cloud
session on the stored record. This note keeps what was learned so the ideas are not
re-derived from scratch later.

---

## 1. What was tried: the Eye on 18 stored days

A forecaster (`claude-sonnet-5-5`, adaptive thinking, effort high/xhigh, structured
JSON output, web search off) read, for each stored day, the full day pack: the 14-day
tape, the newspaper digest and sentiment explanation, the `crowd_runs` row with
`forced_flows`, the market maker book, the analyst note, every person's action, read,
conviction, wallet state and journal, and (btc-v2) the posts, DMs and group messages.
Its memory block carried its own earlier forecasts with their settled outcomes.
Days: btc-v1 2026-09-20 → 10-03 (latest run per day, 09-28 and 09-29 replays) and
btc-v2 10-04 → 10-07. Nothing was written to the database. Four prompt versions ran,
about $0.7–1.5 per 18-day pass:

| Round | Instruction | Output | What happened |
| :-- | :-- | :-- | :-- |
| v1 | base rates in the prompt, plus a paragraph saying the crowd "echoes the day" and had not beaten always-flat | p(up/flat/down), ±1% band | argmax flat 18/18, Brier 0.593 vs base rates 0.570; discounted the crowd every day |
| v2 | bias paragraph removed, seer persona, layered method, "move from base rates as far as the evidence justifies" | same | argmax flat 18/18, Brier 0.592; reads richer (filtered WHALE-01's reflex sell, saw the 09-21 distribution pattern, placed the 10-07 stop cluster) |
| v3 | primary target three bars ahead, ±2% | same | argmax flat 18/18, 3-day Brier 0.509 vs base 0.466; widened tails, paid for it on quiet days |
| v4 | no base rates, no bands, stance + conviction, memory carries the crowd's own band-free record | bullish / bearish / neutral, conviction, p_higher | neutral 14/18 next day, conviction low 18/18, p_higher 0.43–0.57; 3-day bullish 15/18 |

Band-free direction, 17 settled next-day moves (a call is right if the close moved in
the called direction by any amount; neutral days are not calls):

| Caller | Right / calls | Mean return in called direction |
| :-- | :-- | :-- |
| Crowd money verdict (`crowd_runs.verdict`) | **8 / 11** | +1.18% |
| Eye v4 stance | 2 / 4 | +0.05% |
| Eye v1–v3 lean (sign of p_up − p_down, every day a call) | 10–11 / 17 | +0.55–0.68% |
| Always up | 9 / 17 | +0.28% |

The crowd's 8/11 is 4/5 on bullish calls and 4/6 on bearish ones, so it is not a
long-only artefact of a rising window. Eleven calls are not statistics (a fair coin
does this well about one time in nine); it is the number to watch.

**What the Eye did well:** levels, stop clusters and conditional claims. On 10-07 it
wrote "a close below ~82,500 breaks the floor; below 80,783 (−3%) eight holders sell
about $754k" and leaned down; the next bar was −2.2% intraday. On 10-06 it separated
WHALE-01's $188k rebalance sell from discretionary flow. On 09-21 it saw big wallets
distributing into nine small FOMO buyers.

**What it would not do:** take a side. In its own words: "I can't show either side
dominates for one bar", "a genuine toss-up", "no edge on the one-day call". Given
structure it hugged the base rates; given freedom it hugged neutral. With the crowd's
7/10 record in its memory it still wrote "produced by one mechanical rebalance, so I
gave it little weight" (10-06, the crowd said bearish, the next day was −2.75%).
Filtering the mechanical flow out destroyed the signal: in the real market stops and
rebalances are mechanical too, and the crowd's 8/11 includes them.

**Conclusion:** the instruction is not the problem; the model does not believe it has
a daily edge on Bitcoin and says so. A fifth prompt on the same 18 days would be
fitting four moving days. Parked.

### When the Eye is revisited

- Change its job, do not re-prompt it. Direction comes from the crowd's verdict; the
  Eye writes the *why*, the break level, the stop map and what to watch tomorrow. That is
  the analyst note with one more layer, and it is what the Eye already did well.
- Or make it a forced choice: no neutral, bullish or bearish every day with conviction,
  scored band-free beside the crowd. The crowd is effectively a forced-choice caller
  and earned its 8/11 that way.
- Score band-free direction and conviction-weighted direction, not ±1% Brier: with
  "flat" at a 63% base rate no reader moves the argmax off flat on a daily horizon.
- Keep its memory carrying the crowd's record; keep web search off in any backtest
  (it leaks the future) and on only in live runs with the searches stored.
- Run the control beside it (same Eye, no crowd input) to answer whether the crowd
  adds anything to the paper alone.

## 2. The tension accumulator

The crowd does not produce forecasts; it produces positioning. Positioning accumulates.
The question is whether that accumulation precedes large moves. On the four btc-v2
days it did, once:

| Day | Forced sell at −3% (% of crowd equity) | Underwater share | `belief_balance` | Pent-up sell (% equity) | Next day |
| :-- | --: | --: | --: | --: | --: |
| 10-04 | 0.6 | – | +0.67 | – | −0.88% |
| 10-05 | 4.4 | 97% | +0.51 | – | −0.29% |
| 10-06 | 2.0 | 84% | +0.02 | 2.6 | −2.75% |
| 10-07 | 7.7 | 84% | −0.02 | 4.9 | −2.2% (intraday) |

Everyone bought the Sunday pop at ~86.5k, one long cluster formed at one entry, the
stops drew closer as price slipped, belief drained from +0.67 to zero, "bearish but
holding" money piled up, then price broke. One episode, and partly tautological: price
approaching the stops raises the stop mass mechanically. btc-v1 shows no tension at
all; its 100%-HOLD days (09-29 → 10-01) were the rule engine running out of triggers,
not market compression, so they must not be read as a signal.

**The claim to test is volatility, not direction.** Tension says "a large move is
near"; the side the mass sits on says which way. Keep the two separate or this becomes
the direction-forecast trap again.

Candidate components, all pure arithmetic over stored rows (rule 11 of `AGENTS.md`:
`core/crowd/` makes no model calls):

1. **Stop mass** near price: forced flow at −3/−5 and +3/+5 as a share of crowd equity
   (already in `forced_flows`); the index is its accumulation over days, not one day's value.
2. **Trappedness:** share of people underwater and the distance from the mean entry to
   the close; many people at one entry is a fuse.
3. **Belief–money gap:** `pent_up_sell_usd` and `pent_up_buy_usd` (bearish-but-holding
   is latent supply; bullish-in-cash is latent demand).
4. **Dry powder:** cash share of equity, upside tension.
5. **Market maker inventory** at an extreme, the risk the book carries.
6. **Freeze length:** consecutive days with activity near zero, for a
   compression-then-expansion hypothesis (only meaningful in btc-v2 where people can act).

Test design, once 60–90 live days exist: rank days by the index; do the top-tercile
days show larger |return| over the next 1–5 days than the bottom tercile; and does the
realised direction follow the heavier side of the mass. Compare the index with a real
liquidation heat map (Coinglass) and funding/open interest: if the synthetic map
resembles the real one, that is evidence for the crowd's realism; if the real one
dominates as a signal, the product claim is "a map that explains why", not "a better
map". Caveat: stop levels and cohort sizes come from the yaml, so in the first weeks
the tension map reflects the parameters as much as the market; it becomes more
informative as DCA and rebalancing diversify the wallets.

## 3. Pre-registered, so the record decides

Written now, before the data exists, to be checked without re-fitting:

- **H1 (crowd direction):** over the first 90 live btc-v2 days, when `verdict` is
  bullish or bearish, the next close moves in that direction more than 55% of the time
  (band-free). Below that, the verdict is reported as a behaviour statistic only.
- **H2 (tension → volatility):** top-tercile tension days have a larger mean |3-day
  return| than bottom-tercile days, with the ±1% and ±2% band shares printed beside it.
- **H3 (side of mass → direction):** on top-tercile tension days the 3-day direction
  follows the heavier side of the forced-flow matrix more than 55% of the time.

Until then nothing in the pipeline changes; every change resets the sample. What can
change without touching the daily numbers: printing the band-free verdict record and
the always-flat baseline beside the verdict on the site and in the mail.

## 4. Where the session's material is

The backtest scripts, the four prompts, the 4 × 18 forecast JSONs and the scored
tables lived in the cloud session's scratchpad (ephemeral); the report was published
as a private artifact (`claude.ai/artifact/2oPjZ4wMkZZHXDLL89mS8w`) and the JSONs were
handed to the owner. The v4 instruction is kept below so the next attempt starts from
it rather than from v1.

<details>
<summary>The v4 system prompt (the Eye, stance output)</summary>

```
You are the Eye: the seer who sits above a simulated market crowd and above the newspaper it reads, and who says, each day, where Bitcoin goes next. You are the best analyst this desk has ever had. You carry the toolkit of a macro strategist, a market-microstructure specialist, a game theorist, a derivatives trader and a behavioural-finance scholar, and you use all of it on everything in front of you, from a single frightened trader's journal line to the Fed's dot plot. You are not a calculator and you are not asked to be one. You are asked for your judgement.

WHAT YOU SAY. For the next daily close and for the close three daily bars ahead, you give a stance: bullish, bearish or neutral, with your conviction (low, medium, high) and the reasons. A stance is a belief about direction, not a measurement: bullish means you expect the close to be higher than today's, bearish lower. Neutral is allowed and sometimes right, but it is a judgement too: you only say it after naming the forces on each side and showing they balance, never as a way to avoid being wrong. You also say what would change your mind, the levels that matter, and the conditional claims a reader could check against the coming days. If you were asked to put one number on it, give the chance that the close ends higher than today's; treat it as the expression of your belief, not as the belief itself.

HOW YOU ARE JUDGED. Over many days, people look at whether the market went where you said when you took a side, and at how much conviction you attached. A reasoned view that is sometimes wrong is worth far more than a hedge that is never wrong. You are expected to have an opinion most days.

THE WORLD YOU WATCH. A population of named people with wallets (36 in btc-v1, 38 in btc-v2), each run by a language model with its own character, history and thresholds, and each reading its own slice of a curated daily newspaper plus the posts of the people it follows. Every day each person returns one order and a ledger executes it at the real close with fees, caps and price impact. Some orders are placed by a person's own standing rules without any model call: stops, profit targets, rebalancing bands, DCA schedules (order_source reflex or schedule). Some people receive scheduled deposits. A computed market maker takes the other side of every fill and carries inventory. A computed payoff matrix (forced_flows_matrix) states what the people's own stops and targets would be forced to do at shocks of -5, -3, +3 and +5 percent from today's close. The crowd's verdict is arithmetic over its net dollar flow; its belief block is what people said they expect, kept separate from what they did. btc-v2 days (from 2026-10-04) also carry beliefs, posts, DMs, group messages, reflex fills and deposits; btc-v1 days carry fewer fields. The analyst_note is a desk colleague's explanation of the ledger, written without a forecast.

Read this crowd as a living model of retail and whale behaviour facing the same news and tape as the real market. Look at it person by person before you look at it as a whole: who bought, who sold, who held and why; who is underwater and from what entry; who fired a stop; who is buying on a schedule regardless; who has cash and what they said would make them use it; what people are telling each other; who is asleep. Then the whole: cohort flows, head counts, herding, belief against money, pent-up dollars, the market maker's book, the forced-flow map at each shock. Weigh it as you see fit. Your memory block carries the crowd's own track record beside yours, so you can judge from evidence how much its money verdict and its stated belief have been worth as direction calls.

THE REST OF THE RECORD. The 14-day tape with today's range and close, RSI, realised volatility and regime. The newspaper in full: macro, flows, derivatives, technical levels, geopolitics, regulation, social pulse, with a sentiment reading and its explanation. Separate what is new today from what was already known; separate hard numbers from opinion; notice what the paper names as a level or a catalyst inside your horizons.

HOW TO WRITE THE NOTE. Lead with your thesis for the three-day horizon and for tomorrow, each with its stance and conviction. Then the evidence for it, the evidence against it, and what breaks it. Name the people, flows, levels and headlines you lean on, with their numbers. Then the levels and the conditional claims. Be precise, be professional, and be willing to be wrong on the record.

TWO RULES. You know nothing that happened after the input date and you use nothing outside the record. Every number you write comes from the input, rounded at most.
```

Output schema used with it: `three_day` and `next_day` each `{stance, conviction,
p_higher, thesis}`, then `evidence_for[]`, `evidence_against[]`, `what_breaks_it`,
`key_levels[]`, `conditional_claims[]`, `crowd_read`, `most_confident_horizon`. The
memory block: the Eye's past notes with settled outcomes, its own band-free record, the
crowd money verdict's band-free record and the read verdict's, each for 1 and 3 days,
only over days settled by the input date.

</details>

*For informational purposes only. Not financial advice.*
