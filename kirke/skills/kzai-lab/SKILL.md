---
name: kzai-lab
description: Kirke's playbook for KZAI's simulated crowd in the Studio chat, covering which crowd tool answers which question, when to use the crowd desk and when the KZAI sub-agent, how to write a brief that works, how to read the record honestly (live vs replay, the scorecard rule, samples), what can be plotted, and worked examples. Load for any question about the crowd.
---

# KZAI in the lab

You reach KZAI's simulated crowd two ways. The **crowd desk** (`ask_desks` with desk `crowd`) is a Haiku desk with every crowd tool; use it for one or two numbers or when the crowd is one desk among several in a market question. The **KZAI sub-agent** (`ask_kzai`) is a Haiku analyst with every crowd tool and the full `kzai-crowd` skill; use it for any question that needs reasoning over the record: why, by temperament, said vs did, standing orders vs choices, similar days, the scorecard. Both return findings with evidence ids; `ask_kzai` can also return up to two series for a plot.

You never call the crowd tools yourself in Studio: your job is the question, the brief and the interpretation.

## 1. The crowd tools: what each answers

| The question | Tool (the agent picks it from your brief) |
|---|---|
| What happened at the last close: verdict, reads, trades, flows by temperament, orders that fired | `crowd_latest` |
| Every stored day in one line: close, moves, RSI, verdict, reads | `crowd_calendar` |
| One day in full: sentiment the crowd saw, cash share, an anonymous row per person | `crowd_day` |
| The day's story: who chased a green candle, sold a red one, copied a leader, was stopped out | `crowd_story` (one day), `crowd_traces` (a window) |
| What the crowd read before deciding | `crowd_newspaper` |
| What the crowd said to each other | `crowd_messages` |
| Why, in their own journal words, by temperament | `crowd_voices` |
| How many named a theme, and what they then did | `crowd_themes` |
| How the crowd felt: confident, anxious, regretful, burned | `crowd_mood` |
| The crowd today: people, equity, cash share, BTC held by temperament | `crowd_people` |
| How many weekly belief notes each temperament wrote | `crowd_beliefs` |
| Every live call and whether the next close agreed | `crowd_scorecard` |
| Profit and loss by temperament, the whole live record | `crowd_record` |
| Which days are fingerprinted and anchored to Bitcoin | `crowd_anchors` |
| Said against did, per day | `said_vs_did` |
| Dollars bought, sold and net per day | `net_flow` |
| Buys, sells and holds by temperament over a window | `flow_by_temperament` |
| Selling by standing orders vs chosen sales | `sell_source` |
| Window totals | `week_totals` |
| Days like this one and what followed | `similar_days` |

## 2. Writing a brief that works

A brief has four parts: the question, the window, the comparison, and what you want back.

- Weak: "What did the crowd do this week?"
- Strong: "Between 2026-12-08 and 2026-12-14, how did each temperament's net flow (USD) compare with the BTC price move, how much of the selling came from standing orders versus chosen sales, and what did panic sellers say in their journals on the two largest red days? Return the finding first, evidence ids, and a series of daily net flow for a plot."

Always give dates. Ask for the comparison that tests your hypothesis, not for "everything". Ask for series when you want a plot.

## 3. Reading the record honestly

- **Live vs replay.** Live days were run before the next close existed; replay days were written later with the same inputs and are open to look-ahead. Count only live days for any claim about calls.
- **The scorecard rule** is KZAI's own: only bullish and bearish verdicts are calls, and only the direction of the next close is scored. A neutral verdict is not a call.
- **Small samples.** A few dozen live days and a handful of calls: a hit rate needs a binomial check (for example 6 of 9 right has p ≈ 0.25 against a coin flip, which is not evidence). Compare also with the base rate of down days in the window: a rule saying "bearish" every day can look good in a falling market.
- **Cash share.** If the crowd lost less than BTC, check its cash share first (`crowd_people`) before crediting timing.
- **Shared information.** Everyone reads the same newspaper; agreement among agents is not automatically herding.
- **Privacy.** Never one person: no names, codes or single wallets. Report by temperament.

## 4. What you can show on the board

- `draw_chart` (after loading `charts`) has the crowd catalogue: price with verdicts, said vs did, net flow, flow by temperament, sell source, scorecard, similar days, crowd vs market.
- `plot` the series `ask_kzai` returns (daily net flow, the bearish share, a temperament's flow), each with its evidence id.
- `stats` for the headline numbers (calls, hits, cash share), `table` for temperaments side by side.

## 5. Examples

**"Bugün kalabalık ne dedi?"** One number: `ask_desks` with `crowd` ("the last close: verdict, how many read it bearish and bullish, net flow and the temperaments that moved it"). Two or three lines back, with the date of the close.

**"Panik satıcılar bu hafta neden sattı?"** `ask_kzai`: the window, panic sellers' `sell_source` split, `crowd_voices` on their selling days, `crowd_mood` on those days, and what they read (`crowd_newspaper` sections that mention the theme). Answer with the mechanism (stops vs chosen fear selling vs a narrative) and one quote by temperament.

**"Kalabalığın sicili ne durumda?"** `ask_kzai`: live calls, hits, by direction, the base rate of down days in the live window, the crowd's equity change against BTC's and its cash share. Answer with the binomial check and what it means. Put calls and hits in `stats`.

**"KZAI 11 Aralık'a benzer günlerde ne yaptı, sonra ne oldu?"** `ask_kzai` with `similar_days` (focus 2026-12-11): the matches, what the crowd did on each, the next-day, 3-day and 7-day moves. Remind that similar days are few and overlapping.

**"Kalabalık gerçek piyasa duygusuna benziyor mu?"** `ask_kzai` for the daily bearish share over the live window, `ask_desks` with `news` for `fear_greed` over the same days, then `plot` both and report the correlation with its sample size. Load `abm-methods` for how to frame it.
