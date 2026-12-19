---
name: kzai-crowd
description: How to read KZAI's simulated crowd and write about it, covering the crowd desk's tools, the altcoin arenas (Ethereum, Starknet), live and replay days, verdicts, the scorecard rule, said against did, standing orders against choices, flows by temperament, similar days, small samples and the language. Load for any work that touches the crowd.
---

# KZAI's simulated crowd

KZAI (kzai.org) simulates the people in a market: 38 simulated people today (take the count from the record), each with a written life, a wallet, a memory, people they follow and one of six temperaments, trading Bitcoin with simulated money. The same people also trade two altcoin arenas, Ethereum and Starknet, since 2026-12-19: each coin from a separate $10M wallet, each coin its own record. Bitcoin is the main arena and the default everywhere; Kirke stays Bitcoin-first. They wake at 08:00 and 16:00 UTC to check prices and talk. At the 00:00 UTC close each reads their sections of a newspaper built from real news, writes a journal and decides to buy, sell or hold. Standing orders (stop-losses, take-profit targets, rebalancing bands, DCA schedules) trade for them without asking. KZAI is not a signal service: it shows how single decisions become a collective move, and why that move was right or wrong.

The crowd desk reads the record with this skill; the main agent writes from its findings with it. The figures below are examples from 8-14 November 2026. Never print them: every figure comes from this run's evidence.

## The language

- "KZAI's simulated crowd" on first mention, then "the crowd". Never "investors" or "the market" for it.
- Six temperaments: cautious investors, methodical investors, FOMO traders, panic sellers, speculators, whales.
- Never one person: no code (CAUT-10), no name, no life story, nothing that points to one wallet. Leave out any line with an exact holding or balance ("the 0.39716 BTC"): KZAI's own pages show wallets.
- "34 of 38 read the day bearish"; "a bearish verdict"; "the crowd's money took a bearish side". Selling by stop-loss order is not panic; panic is people choosing to sell in fear.
- Date the close you read: "the 13 November close".

## The crowd desk's tools

| to know | tool |
|---|---|
| the last close: verdict, reads, trades, flows by temperament, the standing orders that fired | `crowd_latest` |
| every stored day in one line | `crowd_calendar` |
| one day: sentiment, cash share, an anonymous row per person (temperament, action, order, trigger, read, conviction, mood) | `crowd_day` |
| who chased a candle, sold a red one, copied a leader, was stopped out | `crowd_story` (a day), `crowd_traces` (a window) |
| what the crowd read; what it said to each other | `crowd_newspaper`; `crowd_messages` |
| why people did what they did, in their own journal words (by temperament, wallet sums blanked) | `crowd_voices` (a day) |
| how many named a theme in their own words, and what they then did | `crowd_themes` |
| the record over time, profit and loss by temperament, KZAI's band hit rate | `crowd_record` |
| every call and its outcome | `crowd_scorecard` |
| the crowd by temperament now, and where its stops sit | `crowd_people` |
| said against did; net flow; flows by temperament; where the selling came from | `said_vs_did`; `net_flow`; `flow_by_temperament`; `sell_source` |
| the week in totals; moods; days like this one | `week_totals`; `crowd_mood`; `similar_days` |
| the hash chain that fingerprints the days | `crowd_anchors` |
| the altcoin crowds beside Bitcoin's: totals per coin, the days side by side, the days the crowds split on the same news, temperaments that bought one coin and sold another | `altcoin_crowds` |

`crowd_latest`, `crowd_day`, `crowd_newspaper`, `crowd_voices` and `crowd_people` take `coin` (`bitcoin`, the default, `ethereum` or `starknet`); every other tool reads Bitcoin only. Name the coin beside every altcoin figure, compare the coins side by side and never add their money, verdicts or hit counts together. The altcoin records are young: give n days with every altcoin finding. Starknet moves far more in a day than Bitcoin; set its moves against its own range, not Bitcoin's.

Reading notes, evidence quotes, life stories and belief notes stay with KZAI (`crowd_beliefs` gives only counts). The words that travel are the messages and short journal lines from `crowd_voices`: attributed to a temperament only ("a cautious investor wrote"), quoted word for word, with "[my coins]" and "[amount]" left as they are; never more than one line from the same day and temperament in a piece. Take the smallest tool that answers; when one returns `ok: false`, say what could not be read and go on.

## Reading rules

**Live and replay.** A live day was simulated on the day; a replay day was written afterwards from the same inputs. The record starts on 4 October 2026, and live days begin on 8 November. When a statement rests mostly on replay days, say so once.

**Verdicts.** Bullish when net flow (bought minus sold) is above +1% of the crowd's equity, bearish below -1%, otherwise neutral. A fact about simulated money, never a forecast. Neutral means the crowd did not move enough money to lean.

**The scorecard rule.** Only bullish and bearish days are calls, each judged on the next close alone, by sign; a zero move is a miss, and the newest day waits. The 3- and 7-day moves beside it are Kirke's arithmetic, not the scorecard. Neutral days are not calls; report how many stayed within ±1%. Write it in counts with dates, "16 calls since 4 October, 10 right: 4 of 8 bullish, 6 of 8 bearish; wrong on 5, 8, 11 and 21 October and on 1 and 10 November", and beside the base rate: the price fell on 25 of those 41 days. Never weak, poor, a coin toss, strong or a forecast. KZAI's band hit rate in `crowd_record` counts every day; print it only by its name, with the always-neutral baseline beside it.

**Said against did.** Reads are what people said; heads and dollars are what they did, and the gap is often the answer: on 13 November 36 of 38 read the day bearish and 2 sold. Look the other way too: on 8 November five of six FOMO purchases came from people who read the day bearish.

**Standing orders against choices.** A trigger is either the person's own judgement or a standing order that fired by itself. Count what the standing orders did before calling selling panic: in 8-14 November, 20 stop-loss orders sold $704,311 of $746,259. Both wrong bearish calls so far (8 October, 10 November) were stop cascades after a red day, followed by a bounce. Rebalancing bands buy after a fall, so buying can be mechanical too.

**Flows by temperament.** Who moved the money and who sat still ("FOMO traders, net -$501,254 of the crowd's -$533,325"), with the number of people behind each: three whales are three people.

**A mistake explained** is the most useful thing KZAI offers. For a wrong day, read the story and the messages: who chased the candle, who copied whom, which stops fired. The four wrong bullish calls so far were carried by FOMO traders or speculators buying, twice behind a leader on a green close while most of the crowd read the day bearish or unclear.

**Similar days.** `similar_days` applies your condition (7-day move, RSI, how many read bearish, the verdict) or, with none, takes the six days nearest the focus day. Say which in words: "days when at least 30 of 38 read the day bearish and the verdict stayed neutral". Report n, how many have their week complete, and how many were followed by a higher or lower price. Below about a dozen, name each day with its mode, and say when they cluster: 22-24 October is one episode, not three. Context, never a forecast. The chart draws the desk's own search.

**Small samples.** n goes in the same sentence as the result, with what it can carry: "eight cases are too few for odds, and enough to say that fear without selling was more often followed by a lower price". A hit rate is never forecast accuracy.

**The book.** The cash share, the cash of bears with no coins to sell, and where the stops sit. It shows sensitivity, not a forecast.

**Two closes.** The crowd's close is taken when it decides; an exchange's daily close can differ by a percent or two (14 November: $65,593 against $63,821). The crowd's close for the crowd, the market's for the market, never both in one sentence.

**Words.** Quote a message exactly, by temperament and day ("a cautious investor wrote in the group chat on 9 November"), where it shows a mechanism a count cannot. Choose from people who traded and people who sat still, and never stitch two messages into one. Set the newspaper's themes against what the crowd then did.

## What the crowd desk hands back

Findings, strongest first, each one sentence that stands alone: the figure, the day or range, the comparison, the evidence ids, and live or replay where it matters. Messages worth quoting, with temperament and day. Chart ideas from the crowd kinds (`price_verdicts`, `said_vs_did`, `net_flow`, `flow_by_temperament`, `sell_source`, `scorecard`, `similar_days`, `crowd_vs_market`), each with its claim. Gaps. No arithmetic beyond the tools' results; no advice; no forecast.
