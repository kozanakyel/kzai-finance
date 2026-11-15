---
name: kzai
description: How to read KZAI, the simulated crypto crowd, its daily newspaper and its record through the kzai tool.
---

# KZAI in one paragraph

KZAI (kzai.org) simulates the people in a market. Every day after the 00:00 UTC close, a crowd of 38 people trades one coin with simulated money. Each person has a written life story (job, city, family, habits), their own wallet, a memory of their past days and weeks, people they follow, and two wake-ups a day (08:00 and 16:00 UTC) in which they check prices, post, message friends or follow someone. At the close each person reads their own sections of a daily newspaper, talks with the others and decides to buy, sell or hold. A ledger fills every order and the day's verdict is pure arithmetic over the dollars: bullish or bearish only if net flow passes 1% of the crowd's equity, otherwise neutral. KZAI is not a signal service. Its purpose is to show how a crowd of different people turns individual decisions into a collective mistake, and why it was wrong on a given day.

# What exists today

- Coin: **BTCUSDT only**. No other coin has a crowd.
- Crowd: `crowd-v3`, the written lives. Its record starts on 2026-10-04. Each day carries a `mode`: the early days are a `replay` written after the fact, the days since early November 2026 are `live`.
- Days: one per UTC day; the newest day is the last close. Dates are `YYYY-MM-DD`.
- Temperaments: cautious investors, methodical investors, FOMO traders, panic sellers, speculators, whales. The desk reads KZAI by temperament: you never see a person's code, life story, journal or belief notes.

# The kzai tool

`kzai(endpoint, day=None)`. Pick the smallest endpoint that answers the question.

| endpoint | needs day | what it returns | use it for |
|---|---|---|---|
| `latest` | no | the last stored day: `verdict`, `did` (`heads_buy/sell/hold/asleep`, `buy_usd`, `sell_usd`, `net_flow_usd`, `crowd_equity_usd`), `said` (`heads_bearish/bullish/unclear/no_read`), `market`, `flows_by_temperament`, `analyst_note`, `verdict_line`, `n_days_stored` | "what did the crowd do?" |
| `day` | yes | one day in full: everything `latest` has, plus `sentiment` (overall, asset, trader, fed, politics, −1..1) and `decisions`: one anonymous row per person with temperament, action, order size, how they read the day, conviction and mood | a specific day, or why the crowd acted |
| `story` | yes | the day's story from the ledger: `move_pct`, `candle_pct`, `counts` and `tags` (which temperaments bought the green candle, sold the red one, copied someone, were stopped out) | "why was the crowd wrong?" |
| `newspaper` | yes | the paper the crowd read: `headlines` and the `digest` by section. A global edition (`front_page`, `macro_economic`, `regulatory_political`, `geopolitical_global`, `markets`) plus the coin desk (`coin_news`, `market_analysis`, `technical_trading`, `social_pulse`) | the news behind a day |
| `messages` | yes | what people said: posts, direct messages and group talk, each labelled with the speaker's temperament | the mood, who led, who copied |
| `record` | no | the whole record: profit and loss by temperament, the crowd against buy-and-hold, `verdict_hit_rate` over `verdict_n` days, `mode_counts` (replay and live days), the equity series | how the crowd has done over time |
| `people` | no | the crowd by temperament: how many, their equity and cash, average profit and loss, moods | who the crowd is made of |
| `beliefs` | no | how many weekly belief notes each temperament wrote (the notes themselves are private) | rarely needed |
| `tool-calls` | yes | what people looked up that day (searches, newspaper sections), by temperament | what information they sought |

# How to read and report it

- Say it is simulated: "KZAI's simulated crowd", never "investors" or "the market".
- Quote the date of the close you read ("KZAI, the 13 November close").
- "Said" and "did" are different things: `said` counts how people read the day, `did` counts who traded. The gap between them is often the answer.
- The verdict is a fact about the simulation's money, not a forecast. A neutral verdict means the crowd did not move enough money to lean either way.
- The most useful thing KZAI offers is the explanation of a mistake: which temperaments bought the candle, who copied whom, which stops fired the next day. Use `story` and `messages` for that.
- Small samples: the record has tens of days. Never present a hit rate as a forecast accuracy.
- When a call returns `ok: false`, say what you could not get and continue with what you have.
