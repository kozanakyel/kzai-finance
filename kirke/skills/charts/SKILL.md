---
name: charts
description: The 21 catalogue charts (what each shows, the claim it supports, its desk and variants, when to use it and when not) and how to write a chart's title and reading line. Opens draw_chart. Load when a piece needs a chart.
---

# Charts

A chart is evidence for one claim. Code draws it from the data this run's desks fetched, so it shows exactly the numbers the text cites. You pick the kind, write its title and its reading line, and place its id.

## draw_chart

`draw_chart(kind, title, reading, start=None, end=None, variant=None)`

- `kind`: one of the 21 below. Nothing else can be drawn.
- `title`: the claim, at most 80 characters. `reading`: one line on how to read the chart.
- `start`, `end`: YYYY-MM-DD. Left empty, the kind's usual window ending on the run's last day: seven days for the day-by-day crowd charts, two weeks for `crowd_vs_market`, seven days for `altcoin_crowds`, about sixty days for `price_verdicts`, `scorecard` and `similar_days`.
- `variant`: `said_vs_did` (`bearish`, `bullish`), `crowd_vs_market` (`price`, `etf`), `price_vs_cost_basis` (`mvrv`), `exchange_flows` (`balance`), `stablecoin_supply` (`weekly_change`, `all_chains`), `etf_flows` (`cumulative`); no other kind has one.

It returns the chart id (c1, c2 ...), the evidence id of the rows it drew and a summary. Put the id in your section's `charts`. The page sets a section's first chart after its first paragraph and its second after the second, with your title above and your reading line and the source under it; so the paragraph before a chart makes the claim the chart shows. The figures in your text come from the fact pool and cite its evidence ids; the chart shows them, it is not a new source, and a figure only the chart's summary gives stays out of the text. If the call returns `ok: false`, drop the chart, keep the claim in the text, and never describe a chart that was not drawn. Draw a kind only when its desk ran in this run; the desks' chart ideas say which kinds their data supports.

## Rules

1. No chart without a claim. If the title cannot be a claim, do not draw it.
2. One chart, one claim. At most two in a section, each kind at most once in a piece, and never a chart another section placed.
3. Prefer the crowd chart that fits the claim: who sold, `sell_source`; did they panic, `said_vs_did`; is the crowd right, `scorecard`; what came after days like this, `similar_days`.
4. Writers draw the kinds their brief names, and change a kind only when it cannot show the section's claim.
5. The title says what the reader should see, with the number when the number is the point. It may carry its own counter-case after "but".
6. The reading line is neutral: what is plotted, over what period, which series is which, where to look. Describe only marks named here. Crowd charts use blue for buying, the first series and a call that went right; terracotta for selling and for against; black for the price. On market charts, name the series by what they are; the legend under the chart gives the colours.
7. The text makes the claim and the chart is its evidence. Never "as the chart shows".

## The catalogue

Each kind: what it draws, the claim it carries, when to use it and when not, and an example title and reading line. The examples show the form: take every figure from the findings. Figures in [brackets] are placeholders.

### The crowd (crowd desk)

**`price_verdicts`**: a black line of the close the crowd saw; a blue triangle above it on each bullish-verdict day, a terracotta one below it on each bearish day, neutral days unmarked; a dotted line, labelled replay and live, where live days begin. Carries when the crowd's money took a side and how the price ran around it. Use: the weekly; the crowd's calls over weeks. Not: one day, or a window without calls.
Title: "The crowd's money took a bearish side three times this week, all on live days" · Reading: "The close the crowd saw since 4 October; triangles above the line are bullish verdicts, below it bearish."

**`said_vs_did`** (variant `bearish`: read bearish against sold; `bullish`: read bullish against bought; by default the side with more reads): per day, a blue bar of the people who read the day that way beside a terracotta bar of those who acted on it, counts printed. Carries the gap between what the crowd said and what it did. Use: panic questions, fear without selling, buying against bearish reads; two weeks at most. Not: when reads and trades moved together.
Title: "Every day 25 to 36 read the day bearish; sellers stayed between 1 and 11" · Reading: "For each day, the people who read the day bearish (blue) beside the people who sold (terracotta)."

**`net_flow`**: one bar per day of dollars bought minus dollars sold, in thousands, blue above zero and terracotta below, values printed. Carries which days the crowd's money moved and how hard. Not: for who moved it (`flow_by_temperament`) or how (`sell_source`).
Title: "The crowd was a net seller on three days, each a stop-loss day" · Reading: "The crowd's net flow each day in thousand dollars; bars below the line are days of net selling."

**`flow_by_temperament`**: one row per temperament with its number of people; a terracotta bar to the left for dollars sold and a blue bar to the right for dollars bought, in thousands. Carries which temperaments carried the flow and which sat still. Use: who sold, who bought the dip. Not: a day with a handful of trades.
Title: "FOMO traders carried $501k of the week's $533k net selling" · Reading: "Dollars sold (left) and bought (right) by each temperament over the week, in thousands."

**`sell_source`**: one stacked bar per day of dollars sold, in thousands: terracotta for stop-loss orders with their number inside, grey for other standing orders when there were any, blue for sales people chose; daily totals printed. Carries whether the selling was decided or mechanical. Use: any window with real selling; every panic question. Not: a week with almost no selling.
Title: "Stop-loss orders, not decisions, did 94% of the week's selling" · Reading: "Dollars sold each day, in thousands: terracotta by stop-loss orders, blue by people's own decision."

**`scorecard`**: one bar per call in date order, the next day's move in percent, blue when the next close moved with the verdict and terracotta against it; a black triangle under each bar, up for a bullish call, down for a bearish one. Carries how often the crowd's money was right, on which side, and when it was wrong. Use: the weekly; how often the crowd is right, with the base rate in the text. Not: as proof that the crowd can forecast.
Title: "Six of the crowd's 16 calls went the other way the next day" · Reading: "Each bar is one call and the next day's move: blue went the call's way, terracotta against; triangles show the call's side."

**`similar_days`**: the days of the crowd desk's own similar-days search, or, when it filed none, the six days nearest the last stored day. Per day, a blue bar for the price move the next day and a grey bar for seven days later, with a dash where the week is not complete. Carries what followed days like this one, with n. Use: when the search found three days or more; brief the desk for it first so the text and the chart agree. Not: fewer than three (name the days in the text); never as a forecast.
Title: "On five of eight days like this one, the price was lower the next day" · Reading: "Each pair is one earlier day like 14 November: the move the next day (blue) and seven days later (grey)."

**`altcoin_crowds`**: one row each for the Bitcoin, Ethereum and Starknet crowds, one square per day coloured by that crowd's verdict (blue bullish, terracotta bearish, grey neutral) with the coin's day move printed inside; a dashed box marks the days the crowds split. Carries whether the same people read the same news the same way across coins. Use: the "Altcoin crowds" section, once. Not: to compare the coins' returns (the moves are each coin's own) or before the altcoin arenas have three stored days in the window.

**`crowd_vs_market`** (variant `etf` or `price`): blue bars of the crowd's daily net flow (thousand dollars, left scale) beside terracotta bars of the US spot ETFs' daily net flow (million dollars, right scale), or beside a black line of BTC's exchange close. Carries whether the simulated crowd and the real market moved money the same way. Use: the divergence section. Not: to suggest one caused the other. ETFs trade on US weekdays and report a day or two late, so the `etf` variant has gaps; the `price` line is the exchange close, not the crowd's.
Title: "ETF outflows ran six sessions; the crowd's money left on three days" · Reading: "The crowd's net flow each day (blue) beside the ETFs' net flow each trading day (terracotta)."

### The market

**`price_vs_cost_basis`** (bitcoin_chain): BTC's price against the realized price (the average price paid for all coins) and the short-term holders' cost, which runs seven days late. Carries who is in profit, who is under water, and which level the price crossed. Variant `mvrv`: the MVRV ratio itself (price over realized price). Use: the weekly; a price near or across a cost basis. Not: as a target.
Title: "Recent buyers are under water; the average holder is still 19% in profit" · Reading: "BTC's price, the realized price and the short-term holders' cost (seven days late)."

**`exchange_flows`** (bitcoin_chain): BTC moving onto and off exchanges, and the BTC held on them. Carries whether coins are heading to be sold or leaving for custody. Variant `balance`: the BTC held on exchanges alone. Use: selling-pressure questions. Not: as proof of selling. Both series rest on labelled addresses and can disagree; when they do, the title says so.
Title: "Coins left exchanges on net, yet the exchange balance rose 19,828 BTC" · Reading: "Net BTC moved onto exchanges each day, beside the BTC held on exchanges."

**`stablecoin_supply`** (ethereum): USDT and USDC supply on Ethereum and its weekly change. Carries whether the dollars waiting on Ethereum grow or drain. Use: liquidity. Variant `weekly_change`: the week-by-week change as bars; variant `all_chains`: dollar stablecoins on every chain (the flows desk's figure), so the title says which. Not: without saying "on Ethereum" or "on every chain".
Title: "Stablecoins on Ethereum fell $[x] billion this week, the most since [month]" · Reading: "USDT and USDC on Ethereum in billion dollars, with the change each week."

**`eth_btc`** (ethereum): the price of one ETH in BTC. Carries appetite for risk inside crypto: ETH gaining on BTC means money reaching further out. Use: risk appetite or rotation. Not: as a driver of Bitcoin's price on its own.
Title: "ETH lost ground to BTC for a [third] straight week" · Reading: "The price of one ETH in BTC, day by day."

**`etf_flows`** (flows): the daily net flow of the US spot bitcoin ETFs. Carries US demand through the funds and its streaks. Variant `cumulative`: the running total over the window. Use: the weekly; US demand. Not: without the data's last date, a day or two before the week ends.
Title: "ETF outflows ran six sessions in a row to 12 November" · Reading: "Net flow of the US spot bitcoin ETFs each trading day, in million dollars; the data end on 12 November."

**`coinbase_premium`** (flows): the Coinbase price over the Binance price, a gauge of US buying. Carries whether US buyers pay up or stand aside. Use: US demand, often beside `etf_flows`. Not: one day's reading, which is noise.
Title: "US buyers paid no premium on 27 of the last 30 days" · Reading: "The Coinbase premium over Binance in percent; above zero, US buyers pay more."

**`funding_oi`** (derivatives): the perpetual funding rate and open interest. Carries how much leverage there is and which side pays to hold it. Use: leverage claims. Not: funding as a direction call; positive funding says longs pay, not that the price will rise.
Title: "Longs still pay funding, but open interest fell to its lowest since 17 October" · Reading: "Funding per eight hours (above zero, longs pay shorts) beside open interest in dollars."

**`long_short`** (derivatives): the share of futures accounts that are long, for all accounts and for the largest. Carries how real traders are placed, and whether the big accounts agree. Use: positioning, beside the crowd's cash share in the divergence section. Not: as size; it counts accounts, not dollars.
Title: "Three in four futures accounts are long while large accounts cut theirs" · Reading: "The share of futures accounts that are long, all accounts and the largest, in percent."

**`liquidations`** (derivatives): forced closes of longs and shorts per day on one venue (Gate.io; OKX keeps only the last day), so the title and reading line say "on one exchange". Carries whether a sharp move was forced, and on which side. Use: around sharp moves. Not: a quiet week; never set beside a market-wide total from the news as if they were one measure.
Title: "Long liquidations on [13 November] were the largest of the month" · Reading: "Dollars of long and short positions closed by force each day, on the venues in the source line."

**`btc_vs_assets`** (macro): BTC, the S&P 500, gold and the dollar, each set to 100 on one start day. Carries whether Bitcoin moved with other assets or alone. Use: weekly context; "is this a flight from risk". Not: with a start day picked to flatter a claim; name the day.
Title: "Since 1 October Bitcoin has parted from stocks and gold" · Reading: "Bitcoin, the S&P 500, gold and the dollar index, each set to 100 on 1 October."

**`rates_dollar`** (macro): the US 10-year yield and the dollar index. Carries whether money got tighter or looser. Use: a week when rates or the dollar moved enough to matter. Not: a week they barely moved; name each series' last date.
Title: "The 10-year yield rose to 5.1%, from 4.84% a week earlier" · Reading: "The US 10-year yield in percent beside the dollar index; the index ends on [6 November]."

**`fear_greed`** (news): the Fear and Greed index with BTC's price. Carries how afraid the real market is against its own history. Use: mood; beside the crowd's reads in the divergence section. Not: as a contrarian signal; the index publishes no track record.
Title: "Fear and Greed fell to 10, in the lowest 5% of two years" · Reading: "The Fear and Greed index, 0 for extreme fear to 100 for extreme greed, with BTC's price."

**`search_interest`** (news): Google search interest in bitcoin, relative (100 is the peak of the period shown). Carries whether public attention jumped. Use: a sharp move in interest. Not: a flat week; never as a count of searches.
Title: "Searches for bitcoin rose to their highest since [month]" · Reading: "Google search interest in bitcoin; 100 is the peak of the period shown."
