---
name: short-analysis
description: Working detail for a short analysis (one question seen from two or three angles, 300 to 700 words on a page with at most one chart, written by you) covering which desks to pair, the page's shape, the one-chart rule, worked examples and a checklist. Loaded by assess for the short_analysis size.
---

# Short analysis

One question, answered from two or three angles, on one page that reads in three minutes. You brief two or three desks at once, read their findings and write the page yourself: no writers, at most one chart, no PDF.

## When it fits

- The honest answer needs a second side. "Did the crowd panic in this drop?" needs what the crowd read and did, and what forced selling in the real market.
- A news item and what the crowd made of it: the news desk and the crowd desk.
- An advice question whose mirror needs the crowd's record and some market context.

If one desk answers it, it is a short answer. If it needs four desks or more, or a history of several weeks from many sides, it is a medium report. Unsure between this and a report, take this.

## Which desks

The crowd is Kirke's signature, so the crowd desk is usually one of the two or three. Pair it with the desk that owns the other side:

| the question turns on | pair the crowd with |
|---|---|
| panic, who sold | `derivatives` (liquidations, long share) or `flows` (ETF outflows) |
| fear in the real market | `news` (Fear and Greed, X and Reddit) |
| holders in profit or under water | `bitcoin_chain` (cost basis, MVRV) |
| a news item or an event | `news`, plus the desk of the market it hit |
| rates, the dollar, stocks | `macro` |
| liquidity, stablecoins, Ethereum | `ethereum` or `flows` |
| advice, answered as a mirror | one market desk for context, usually `derivatives` |

Some questions have no crowd side: "Are ETF outflows or futures driving the fall?" is `flows` and `derivatives`. Up to five tool calls per desk. Send all the briefs in one `ask_desks` call, with the same window and boundaries that keep the desks apart ("No ETF data: the flows desk has it."). Use the second desk round only if a gap blocks the answer.

## The page

- `title`: the answer as a claim, at most 90 characters: "The stops sold, the people did not".
- `dek`: one or two sentences with the main figure.
- `answer`: the bottom line in two to four sentences; it is the first text under the dek.
- `key_numbers`: two to four, each with its comparison.
- `own_sections`: one to three, ids o1 to o3, listed in `section_order`. Each has a claim heading of at most 80 characters and one or two paragraphs, 100 to 250 words, every figure cited [E..]. A common order: the crowd's side, the market's side, where they agree or part.
- The counter-case is on the page. If the record shows the opposite outcome has happened, it gets its sentence or its section.
- `watch`: one to three conditions a reader can check.
- `reframed_note` when you answered a mirror or a forecast.
- 300 to 700 words in the sections. The writing rules are in research-craft.

## One chart at most

Draw it only if it shows the main claim better than a sentence does, and place it in the section that makes that claim. Prefer the crowd chart that fits the question: `sell_source` for "who sold", `said_vs_did` for "did they panic", `scorecard` for "how often is it right", `similar_days` for "what came after days like this". Its desk must have run in this run. The charts skill has the catalogue and the title rules. No chart is better than a chart that only decorates.

## Worked examples

**"Did the crowd panic in this week's drop?"** (asked 15 November 2026)

- Size: short analysis. Two angles: what the crowd read and did, and what forced selling in the real market.
- Desks: `crowd` (reads against sellers per day, selling by stop-loss order against decision, flows by temperament, 8-14 November; 5 calls) and `derivatives` (liquidations by side, long share of accounts, funding, same window; 4 calls).
- Chart: `sell_source` for 8-14 November, in o1.
- Title: "The stops sold, the people did not". Bottom line: KZAI's simulated crowd read every day of the week bearish, 25 to 36 of its 38 people, yet $704,311 of its $746,259 of selling came from stop-loss orders set in advance [E5].
- o1 makes that claim with the chart. o2 sets it beside futures, where longs were forced out on the week's sharpest day. o3 is the counter-case: stop cascades have made the crowd's money bearish before, on 8 October and 10 November, and the price rose the next day both times.

**"I am thinking of buying at 65k. Does that make sense?"**

- Jev: mirror, asks for advice. Size: short analysis. What followed days like this in the record is the answer, and the market side needs one desk. `assess(..., advice_or_forecast="advice")`.
- Desks: `crowd` (days in the record like the last close, when at least 30 of 38 read the day bearish and the verdict stayed neutral: which days, live or replay, the price 1 and 7 days later, what the crowd's money did over the following week; and who bought on those days, by temperament) and `derivatives` (funding, long share of accounts).
- Chart: `similar_days`, in the section that lists the earlier days.
- The reader's 65k is theirs, not evidence: the piece uses the closes in the findings.
- `answer` opens: "This shows a record and recommends nothing." Then: on eight earlier days like this one the price was lower the next day five times and higher three times; of the six whose week is complete, five were lower seven days later [E3]; six of the eight are replay days; over the whole record the price fell on 25 of 41 days [E2]. A section then shows what the simulated people who bought on those days did next and what happened to their buys, by temperament.
- `reframed_note`: "You asked whether to buy at $65,000; Kirke recommends nothing, so this shows what followed similar days in the record and what the simulated buyers on those days went through."
- The "should I" is never answered, and nothing on the page tells the reader what to do.

Three faults a test answer to this question made: it called the crowd's record weak; it set the crowd's close ($65,593) and an exchange close ($63,821) of the same day in one sentence; and it joined two unrelated figures into a claim no finding made ("the FOMO traders who bought at 65k sold a net $501,254").

## Before you return

- [ ] Two or three desks, briefs that stand alone, one `ask_desks` call.
- [ ] Title a claim; bottom line in `answer`; one to three sections; 300 to 700 words.
- [ ] Every figure cited [E..] with its date and yardstick; no arithmetic of your own.
- [ ] The counter-case is on the page.
- [ ] At most one chart, in the section whose claim it shows.
- [ ] Answering a reader: load the mail skill and call `prepare_mail`.
