---
name: weekly-issue
description: Working detail for the Sunday weekly issue covering the cover list every issue must have (the week's story and the Altcoin crowds section among them), the balance of the crowd half and the market half, 10 to 14 charts, the steps in order with the seven desk briefs, and the checklist. Loaded by assess for weekly_issue.
---

# The weekly issue

Kirke's weekly is a research letter on Bitcoin in two halves of about equal weight: what KZAI's simulated crowd read and did this week, and what the real market did, told from real data as well as the best on-chain letters tell it. The crowd is Kirke's signature; nobody else has it. The market half must stand next to Glassnode's The Week On-chain on its own. Where the two meet is the section only Kirke can write.

The run gives you the issue number, the week (seven UTC days ending with the last close) and the previous issue's watch list. You return a draft; the owner reads it, and it is published only when he says so.

## The cover list

Every issue covers these seven (the sixth once the altcoin crowds have three stored days in the week). After the first two, their headings, order, number of sections and length are yours, decided from this week's findings.

1. **Last week's conditions, checked**, first: each condition on the previous watch list, whether it happened, with its figure. Say plainly when the market went against last week's reading. The first issue has none.
2. **The week's story**, in the first written section after last week's conditions: the event the press most tied to the week's largest move. What happened and on which dates; how many outlets ran it, from the news desk's press count; what named analysts said it caused, attributed; and what the claim rested on against what was shown. When at least a third of the week's dated Bitcoin headlines share one theme, the title or the dek names it. A week with no such theme says so in one line and moves on. Tell it as a dated sequence, one step per sentence: the first announcement or report, by whom and on which day; each later step with its date and the outlet; the largest daily move beside it; the denials or corrections and when they came. Keep it to the story: rates, the Fed, the calendar and the other assets belong in the market half, not here.
3. **The crowd.** This week's calls inside the whole scorecard, with the wrong dates and the base rate; what the crowd read against what it did; who moved the money, by temperament, and whether by decision or by standing order; what it said in its messages and read in its newspaper; the earlier days like this week's last day, and what followed them.
4. **The market.** Where holders stand (cost basis, MVRV); where capital goes (ETF flows, stablecoins, the Coinbase premium); the chain (exchange flows and balance, activity); leverage and positioning (funding, open interest, long share, options, liquidations); macro (rates, the dollar, stocks and gold); the rest of the week's news.
5. **Where they diverge.** The crowd beside the real market on the same questions (fear, positioning, who sold), concretely: "in futures three in four accounts are long; in the crowd 60% of equity is cash".
6. **Altcoin crowds**, near the end, before what to watch, under that heading or a claim that names it: the same simulated people trading Ethereum and Starknet from separate wallets, set against the Bitcoin crowd. Short (150 to 300 words) and built on contrast, never a second scorecard: the sharpest day the crowds split on the same news, with one quoted line per coin from that day (`crowd_voices` with `coin`); temperaments that bought one coin and sold another; whether the altcoin crowds read the week the way the Bitcoin crowd did, in verdict counts with n days. One `altcoin_crowds` chart. Each coin's figures stand alone: never add them up, and name the coin beside every number. Starknet's moves are set against its own range. A week where all three crowds agreed says so in two sentences and why that matters.
7. **What to watch next week.** Three to five checkable conditions in `watch`, each with a level or a date and what it would mean. Next week's issue opens by checking them.

## Balance

About half the words and half the charts on each side, with the divergence section between them. The week's story counts on the market side. An issue that is 80% crowd fails, however good the crowd half is. A market section is not a recap: one claim, a number with a yardstick from the series' own history ("in the lowest 4% of two years", "the lowest close since 16 August"), its source named, and what the reading means for holders, buyers or leverage.

## Charts: 10 to 14

Plan them in the outline, at most two per section, so the briefs add up to 10 to 14; choose the kinds that carry this week's claims and never draw one to fill a slot. A usual spread: four to six crowd charts (`scorecard` or `price_verdicts`, `said_vs_did`, `sell_source`, `flow_by_temperament`, `similar_days`), five to seven market charts, and `crowd_vs_market` for the divergence. If the writers drew fewer than ten, ask for the missing kinds in `rewrite_section` notes.

## The steps

1. `assess` has run: `weekly_issue`, the week, all seven desks. Load the mail skill too.
2. One `ask_desks` call with the seven briefs below. Each of last week's conditions goes into the brief of the desk that can check it, with the level the last issue named, inside an existing question when the brief already has six.
3. Read the reports. Settle each condition (met, not met, not checkable) with its evidence id. Use the second desk round only for a gap that blocks a cover item.
4. Thesis and outline, 5 to 10 written sections, as the report skill describes. s1 checks last week's conditions, with your verdicts and their evidence ids in its angle; when the verdicts are plain, write it yourself as a short o1 instead. The next section tells the week's story from the news desk's findings, with the crowd's reading of the same news where the crowd desk found it. The rest is an argument, not the cover list in order.
5. `write_sections(thesis, outline)`.
6. Your parts, from the sections: the title, the dek (one of them names the week's story when a third or more of the week's headlines share its theme), four to six `key_numbers`, the `watch` list.
7. `edit(title, dek)`; fix with `rewrite_section`; a second `edit` only if figures changed. Check an o1 yourself: the editor does not read it.
8. `prepare_mail` with the week's finding as its subject, for the owner's preview. Return. Code renders the page and the PDF, stores the draft and mails the owner; no reader gets anything.

## The seven briefs

The window is the week for all seven. Tool calls in brackets. Each objective names the issue and the week; each question asks for its yardstick.

- **crowd** (13). The crowd half. Each day's reads, buyers and sellers, net flow, verdict, live or replay; this week's calls within the whole scorecard, the wrong dates, the base rate; flows by temperament and selling by standing order against decision; messages worth quoting, by temperament, from those who traded and those who sat still, and what the newspaper led with; the days in the record like the week's last day, and what followed; the book now (cash share, moods, what standing orders do at plus and minus 3% and 5%). Then the altcoin crowds (altcoin_crowds for the week): each coin's verdict counts and net flow, the days the crowds split, sharpest first, the temperaments that moved opposite ways, and one journal line per coin on the sharpest split day. Boundaries: no market data beyond the crowd's own close.
- **bitcoin_chain** (6). Price against the realized price, the short-term holders' cost and the 200-week average; MVRV and when it was last this low or high; exchange net flows and balance over 7 and 30 days, and whether they agree; activity against the year. Boundaries: say which series run late.
- **ethereum** (4). USDT and USDC supply on Ethereum and the week's change against the year; WBTC supply; ETH/BTC this week and against the year. Boundaries: only what bears on Bitcoin.
- **flows** (6). Daily US spot ETF net flows, any streak, the 20-session sum against its history, the data's last date; IBIT holdings; the Coinbase premium and the days it was negative; total stablecoin supply over 7 and 30 days. Boundaries: stablecoins on Ethereum alone belong to the ethereum desk.
- **derivatives** (6). Funding (7-day average) against its range; open interest in dollars and in BTC; the long share of all accounts and of the largest; taker buying against selling; put/call and implied volatility; liquidations by side on the week's biggest days. Boundaries: name the venues behind each figure.
- **macro** (5). Bitcoin, the S&P 500, the Nasdaq, gold and the dollar over the week and since a fixed start; the 2- and 10-year yields and the gap to the Fed rate; next week's calendar. Boundaries: each series' last date.
- **news** (6). First, the week's story: which theme led the dated Bitcoin headlines in the window, with its share of all headlines and the outlets that ran it (press_headlines); the day of the week's largest move and what outlets and named analysts said caused it, attributed; what the claim rested on and who disputed it; and the story's steps as a dated timeline, one finding per step (what was announced or reported, by whom, on which day). Then: what X and Reddit talked about; search interest; Fear and Greed against its history. Boundaries: what happened kept apart from what was said; a cause only as someone's words.

## What a good issue reads like

Claims as headings: "The week's selling was stop-loss orders, not decisions"; "Long positions still pay funding, but dollar open interest has shrunk". Every figure with its date, yardstick and citation. A crowd message, by temperament, where it shows the mechanism better than a count. A divergence section with figures from both sides in one paragraph. Watch conditions with levels. Those two headings are from the first issue (16 November 2026) and show the form only: never reuse them. This week's headings come from this week's findings.

## Before you return

- [ ] The seven cover items, last week's conditions first and the week's story next; Altcoin crowds short, contrast-led and just before what to watch.
- [ ] When a third or more of the week's headlines share one theme, the title or the dek names it.
- [ ] Crowd and market about equal in words and charts, with one divergence section.
- [ ] 10 to 14 charts, at most two per section, no kind twice, each titled with a claim.
- [ ] 1,800 to 3,000 words in 5 to 10 written sections.
- [ ] Every figure cited, dated and set against a yardstick; the crowd's close and the market's close never in one sentence; late series dated.
- [ ] The scorecard in counts with the base rate and the wrong dates; replay days named once.
- [ ] Three to five watch conditions, each checkable next Sunday.
- [ ] No advice, no forecast, no simulated person named.
- [ ] `prepare_mail` called for the owner's preview; nothing sent.
