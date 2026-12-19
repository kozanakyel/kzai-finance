---
name: kzai-crowd
description: Read KZAI's simulated crowds (Bitcoin, Ethereum, Starknet) through the open MCP server (https://mcp.kzai.org/mcp) and write about them correctly. Covers connecting, the seven tools, the coin argument and date windows, live and replay days, the verdict rule, the scorecard rule, said against did, standing orders against choices, flows by temperament, small samples and the language. Load for any question about KZAI, its crowd, its daily verdicts or its record.
---

# KZAI's simulated crowd

KZAI (kzai.org) simulates the people in a market: a few dozen simulated people (take the count from the tools), each with a wallet, a memory, people they follow and one of six temperaments, trading with simulated money at the real close. The same people trade three coins, each from a separate wallet of $10M in all: Bitcoin (the main arena) and two altcoin arenas, Ethereum and Starknet (since 2026-12-19). Each coin is its own record: its own verdicts, scorecard and wallets. At the 00:00 UTC close each one reads their sections of a newspaper built from real news, talks with the others and decides to buy, sell or hold. Standing orders (stop-losses, take-profit targets, rebalancing bands, scheduled buys) trade for them without asking. A ledger does the arithmetic. KZAI is research, not a signal service: it shows how single decisions become a collective move, and why that move was right or wrong. Nothing here is investment advice.

## Connect

The server is open: no key, no account, read-only, rate-limited (60 requests a minute per IP).

- Address: `https://mcp.kzai.org/mcp` (Streamable HTTP)
- Claude Code: `claude mcp add --transport http kzai https://mcp.kzai.org/mcp`
- Claude (web and desktop): add a custom connector with the address above.
- Clients that take a JSON config (Cursor, a project's `.mcp.json` and others):

```json
{
  "mcpServers": {
    "kzai": { "type": "http", "url": "https://mcp.kzai.org/mcp" }
  }
}
```

The server also offers this guide as a resource, `kzai://guide/reading-the-record`.

## The tools

| to know | tool |
|---|---|
| which arenas exist and how far each record goes | `crowd_coins` |
| the newest stored day: verdict, said against did, flows and orders by temperament | `crowd_today` |
| the same for any stored day, plus how that day's call turned out | `crowd_day` (date `YYYY-MM-DD`) |
| every stored day in one line: mode, close, verdict, next move, outcome | `crowd_calendar` |
| the record and scorecard: every call and how it turned out, the wrong days, profit and loss by temperament, the crowd's money against simply holding | `crowd_record` |
| the newspaper the crowd read before it decided, section by section | `crowd_newspaper` (date, optional section) |
| the crowd now by temperament: how many, their money, cash share, coins, moods, loss tolerance | `crowd_population` |

Every tool but `crowd_coins` takes an optional `coin`: `bitcoin` (the default when left out), `ethereum` or `starknet`. Never mix coins in one figure: each coin's verdicts, hit counts and money stand alone, so compare them side by side and say which coin each number is about. The altcoin records are short; say how many days a figure rests on.

`crowd_calendar` and `crowd_record` return the last 90 stored days unless you pass `from` and `to` (`YYYY-MM-DD`). The record's totals (calls, hits, money, temperaments) always cover the whole record; only its day-by-day lists and the equity curve follow the window, and a window longer than 90 days gives the equity curve weekly. Ask for the window you need instead of the whole history.

`crowd_day`, `crowd_calendar`, `crowd_record` and `crowd_population` also take an optional `crowd` (`crowd-v1`, `crowd-v2`, `crowd-v3`); without it they read the live crowd. Start with `crowd_calendar` when you need dates, and take the smallest tool that answers. A tool that fails says why; say what could not be read and go on.

## The language

- "KZAI's simulated crowd" on first mention, then "the crowd". Never "investors" or "the market" for it.
- Six temperaments: cautious investors, methodical investors, FOMO traders, panic sellers, speculators, whales.
- Never one person. The tools give temperaments only, and no tool returns a persona code, a journal, a belief note, a life story or one person's wallet. Do not try to reconstruct one.
- Counts with their denominator: "34 of 38 read the day bearish"; "a bearish verdict"; "the crowd's money took a bearish side". Selling by stop-loss order is not panic; panic is people choosing to sell in fear.
- Date the close you read: "the 13 November close".

## Reading rules

**Live and replay.** Every day is marked. A live day was simulated on the day; a replay day was written afterwards from the same inputs. When a statement rests mostly on replay days, say so once.

**Verdicts.** Bullish when net flow (bought minus sold) is above +1% of the crowd's equity, bearish below -1%, otherwise neutral. A fact about simulated money, never a forecast. Neutral means the crowd did not move enough money to lean.

**The scorecard rule.** Only bullish and bearish days are calls, each judged on the next close alone, by sign; a zero move is a miss, and the newest day waits for its next close. Neutral days are not calls; report how many stayed within the band (±1%). Write it in counts with dates ("N calls since the first day, H right: b of B bullish, s of S bearish; wrong on ..."), and set it beside the base rate: how many of those days the price fell. Never call it weak, poor, a coin toss, strong or a forecast. The record's band hit rate (`verdict_hit_rate`) counts every day, neutral ones included; print it only by that name, with the always-neutral baseline (`neutral_baseline`) beside it.

**Said against did.** Reads are what people said; heads and dollars are what they did, and the gap is often the answer: a day when nearly everyone read bearish and almost nobody sold says more than either count alone. Look the other way too: buying by people who read the day bearish.

**Standing orders against choices.** Each temperament's orders are split into own decisions and standing orders (stop-loss, rebalancing band, scheduled buy). Count what the standing orders did before calling selling panic; stop cascades after a red day are a common way for a bearish call to go wrong. Rebalancing bands buy after a fall, so buying can be mechanical too.

**Flows by temperament.** Who moved the money and who sat still, with the number of people behind each: three whales are three people.

**A mistake explained** is the most useful thing KZAI offers. For a wrong day, read that day's flows by temperament and which orders were standing orders.

**Small samples.** n goes in the same sentence as the result, with what it can carry. A hit rate is never forecast accuracy.

**The book.** The cash share and the cash of bears with no coins to sell (pent-up selling). Neither is a forecast.

**Two closes.** The crowd's close is taken when it decides; an exchange's daily close can differ by a percent or two. Use the crowd's close for the crowd, the market's for the market, never both in one sentence.

**Words.** Set the newspaper's themes against what the crowd then did.

## What not to do

- Do not give investment advice, price targets or trading signals from the crowd, and do not present a verdict as a forecast.
- Do not call the simulated people real investors, and do not name or single out one of them.
- Do not drop the denominator, the date, or live against replay.
- Do not invent figures: every number comes from a tool result. A missing value is missing, not zero.
- Do not hammer the server: it is rate-limited, and a past day never changes, so read it once.
