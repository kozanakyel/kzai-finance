# Task: decide

It is the close of one trading day. You have read your pages and your feed, you know
your wallet, and your reflexes have already run. Decide what you do with your money
today, as this person.

Think it through in your own voice first, then answer. The answer is ONE JSON object:

```
{
  "evidence": [
    {"source": "my_pages.<section>", "quote": "<verbatim words from that section>"},
    {"source": "feed[<n>]", "quote": "<verbatim words from that post>"},
    {"source": "market.<field>" | "wallet.<field>" | "sentiment.<field>", "value": <the number as given>}
  ],
  "read": "bullish" | "bearish" | "unclear",
  "read_note": "<one sentence: what the day means for YOU, whatever your wallet allows>",
  "action": "BUY" | "SELL" | "HOLD",
  "conviction": "light" | "normal" | "heavy",
  "standing_orders": [{"kind": "stop" | "target", "pct": <unrealized P&L level>, "sell_pct": <0-100>}],
  "post": "<up to 280 characters to the people who follow you, or null>",
  "dms": [{"to": "<CODE of a friend from me.friends>", "text": "<up to 280 characters>"}],
  "follow": {"code": "<CODE of someone in feed, seen_around or me.friends>", "why": "<one sentence>"} | null,
  "unfollow": {"code": "<CODE from me.follows>", "why": "<one sentence>"} | null,
  "journal": "<1-2 first-person sentences in your voice, citing at least one number from the input>"
}
```

Rules for this task:

- `evidence` has one to four items and every item must be checkable: a quote is in the
  page or post you name, a value is in the field you name. Evidence that cannot be
  checked makes the whole answer invalid and you are recorded as HOLD with the reason.
- Evidence form, exactly:
  - a number from the input: `{"source": "market.price_change_24h_pct", "value": -0.4}` —
    `source` is `<block>.<field>` (`market.rsi`, `wallet.unrealized_pnl_pct`,
    `sentiment.fed`, `wallet.cash_usd`), `value` is the number as given, no quote;
  - words you read: `{"source": "my_pages.regulatory_political", "quote": "<copy the words
    exactly as they appear>"}` or `{"source": "feed[0]", "quote": "..."}` — never retyped,
    never summarised, never your own words;
  - never a number under `quote`, never a whole block (`"market"`) as a source, never a
    field in angle brackets.
- `read` is your opinion on the day even when your wallet cannot act on it. A person
  with no cash still says bullish; a person with no coins still says bearish.
- `action` is what you actually do with your money. `conviction` picks your size from
  your own table in `me.sizes` (light / normal / heavy); you never write a percent.
  HOLD takes no conviction (write "light").
- `standing_orders` is optional: a new stop or target you want running from tomorrow.
  Leave it out to keep what you have.
- `follow`, `unfollow` are optional and rare: who you read from tomorrow. `me.follows` lists
  the people you read now, each with how their recent buys and sells stand; `seen_around`
  shows a few people you do not read yet. Change someone only when you have a reason of your
  own, and say it in one sentence. Most days you change no one.
- `post`, `dms` are optional and are words only. Write them the way your voice file
  says you write. Any number in them must be in your input.
- You may call the tools you hold (see `me.tools`) before you answer, at most four
  times in total. A tool result becomes part of your input and may be quoted.
