---
name: kzai
description: How to read KZAI, the simulated crypto crowd, its daily newspaper and its record through the kzai tool. Load before the first KZAI call in a conversation.
---

# KZAI in one paragraph

KZAI (kzai.org) simulates the people in a market. Every day after the 00:00 UTC close, a crowd of 38 people trades one coin with simulated money. Each person has a written life story (job, city, family, habits), their own wallet, a memory of their past days and weeks, people they follow, and two wake-ups a day (08:00 and 16:00 UTC) in which they check prices, post, message friends or follow someone. At the close each person reads their own sections of a daily newspaper, talks with the others and decides to buy, sell or hold. A ledger fills every order and the day's verdict is pure arithmetic over the dollars: bullish or bearish only if net flow passes 1% of the crowd's equity, otherwise neutral. KZAI is not a signal service. Its purpose is to show how a crowd of different people turns individual decisions into a collective mistake, and why it was wrong on a given day.

# What exists today

- Coin: **BTCUSDT only**. Any other symbol returns 404 ("no crowd run stored"). ETH, SOL, PAXG and STRK are registered but have no crowd yet.
- Crowd: `crowd-v3` (the written lives, live since 2026-11-09; its first 36 days, 2026-10-04 → 11-08, were a backfill). Earlier crowds `crowd-v2` (persona agents) and `crowd-v1` (checklist) stay stored; pass `population` only when the user asks about them.
- Days: one per UTC day; the newest day is the last close. Dates are `YYYY-MM-DD`.

# The kzai tool

`kzai({ endpoint, symbol = "BTCUSDT", day?, population? })`. Pick the smallest endpoint that answers the question.

| endpoint | needs day | what it returns | use it for |
|---|---|---|---|
| `latest` | no | the last stored day: `run` (verdict inputs: `heads_buy/sell/hold/asleep`, `buy_usd`, `sell_usd`, `net_flow_usd`, `crowd_equity_usd`, `close`), `verdict_line`, `n_days_stored` | "what did the crowd do?" |
| `day` | yes | one day in full: `run`, `market` (close, 24h/7d change, RSI, volatility), `sentiment` (overall, asset, trader, fed, politics, −1..1), `narrative` (the analyst's note on the day), and each person's decision | a specific day, or why the crowd acted |
| `story` | yes | the day's story from the ledger: `move_pct`, `candle_pct`, `tags` (who bought the green candle, who sold lower, who copied whom, stops that fired), `counts`, `copied` | "why was the crowd wrong?" |
| `newspaper` | yes | the paper the crowd read: `digest` by section. Since 2026-11-09 a global edition (`front_page`, `macro_economic`, `regulatory_political`, `geopolitical_global`, `markets`) plus the coin desk (`coin_news`, `market_analysis`, `technical_trading`, `social_pulse`); older days have the six older sections | the news behind a day |
| `messages` | yes | what people said: posts, direct messages and group talk (`from`, `to`, `kind`, `round`, `text`) | the mood, who led, who copied |
| `record` | no | the whole record: cohort P&L by type, crowd P&L against buy-and-hold, the market-maker's book, `verdict_hit_rate` over `verdict_n` days | how the crowd has done over time |
| `people` | no | the 38 people: type, follows, groups, beliefs, recent messages, cash. Large | only for questions about specific people |
| `beliefs` | no | weekly notes people wrote about themselves | how a person's view changed |
| `tool-calls` | yes | what people looked up that day (searches, newspaper sections, their notebook) | what information they sought |

# How to read and report it

- Say it is simulated: "KZAI's simulated crowd", never "investors" or "the market".
- Quote the date of the close you read ("KZAI, the 8 November close").
- The verdict is a fact about the simulation's money, not a forecast. A neutral verdict means the crowd did not move enough money to lean either way.
- The most useful thing KZAI offers is the explanation of a mistake: which people bought the candle, who copied whom, which stops fired the next day. Use `story` and `messages` for that.
- Small samples: the record has tens of days. Never present a hit rate as a forecast accuracy.
- When a call returns `ok: false` or 404, say what you could not get and continue with the analysts.
