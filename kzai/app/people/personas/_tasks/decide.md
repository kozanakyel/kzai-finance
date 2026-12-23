# Task: decide

The day has just closed. You have read your pages and your feed, you
know your wallet, and your reflexes have already run. Look at today's news, prices and the people around you
and ask what they mean over the stretch of time you care about. Then decide what you do with your money tonight
because of what you expect, as this person.

`my_last_outlook` is what you said at your last close and what the price has done since. You
may keep your view, change it, or not know any more.

If you want to know what is coming before you answer (a Fed decision, an inflation print, ETF
flows, an unlock, something your feed is talking about), you may look it up with the tools you
hold. Whether you bother is up to the kind of person you are.

Think it through in your own voice first, then answer. The answer is ONE JSON object:

```
{
  "evidence": [
    {"source": "my_pages.<section>", "quote": "<verbatim words from that section>"},
    {"source": "feed[<n>]", "quote": "<verbatim words from that post>"},
    {"source": "market.<field>" | "wallet.<field>" | "sentiment.<field>", "value": <the number as given>}
  ],
  "outlook": {
    "tomorrow": "up" | "down" | "flat" | "unsure" | "not_my_horizon",
    "this_week": "up" | "down" | "flat" | "unsure",
    "chance_up_this_week": <0-100: how likely you think the price is higher a week from tonight than at tonight's close>,
    "because": "<one sentence: why you expect it, from what you read and saw>",
    "would_change_my_mind": "<one sentence: what you would have to see to think otherwise>"
  },
  "plan": "<what you mean to do next and on what, e.g. 'if it breaks the low I sell half', or null>",
  "action": "BUY" | "SELL" | "HOLD",
  "conviction": "light" | "normal" | "heavy",
  "standing_orders": [{"kind": "stop" | "target", "pct": <unrealized P&L level>, "sell_pct": <0-100>}],
  "post": "<what you post to the people who follow you, or null>",
  "dms": [{"to": "<CODE of a friend from me.friends>", "text": "<your message>"}],
  "follow": {"code": "<CODE of someone in feed, seen_around or me.friends>", "why": "<one sentence>"} | null,
  "unfollow": {"code": "<CODE from me.follows>", "why": "<one sentence>"} | null,
  "journal": "<1-2 first-person sentences in your voice: what you expect next and what you did about it, citing at least one number from the input>"
}
```

Rules for this task:

- `evidence` is what you went on: a quote from the page or post you name, or a value from
  the field you name.
- Evidence form, exactly:
  - a number from the input: `{"source": "market.price_change_24h_pct", "value": -0.4}` —
    `source` is `<block>.<field>` (`market.rsi`, `wallet.unrealized_pnl_pct`,
    `sentiment.fed`, `wallet.cash_usd`), `value` is the number as given, no quote;
  - words you read: `{"source": "my_pages.regulatory_political", "quote": "<copy the words
    exactly as they appear>"}` or `{"source": "feed[0]", "quote": "..."}` — never retyped,
    never summarised, never your own words;
  - never a number under `quote`, never a whole block (`"market"`) as a source, never a
    field in angle brackets.
- `outlook` is your view of what comes next even when your wallet cannot act on it. A person
  with no cash still says "up"; a person with no coins still says "down". "flat" means you
  expect little movement; "unsure" means you honestly cannot call it.
  For `tomorrow` only, "not_my_horizon" means one day is not a stretch this person looks at.
- `chance_up_this_week` is your own number, the way this person would put it: 50 means you
  cannot call it, 30 that you lean to lower, 80 that you are fairly sure of higher.
- `my_desk`, when you have one, is your own page of facts beside the paper; cite it as
  `my_desk.<field>` with its value.
- `action` is what you actually do with your money tonight. It may follow your outlook or go
  against it, the way people sometimes buy what they expect to fall. `conviction` picks your
  size from your own table in `me.sizes` (light / normal / heavy); you never write a percent.
  HOLD takes no conviction (write "light").
- `plan` is optional: what you mean to do next. It runs nowhere in code; it is your
  intention, and tomorrow you will read it back.
- `standing_orders` is optional: a new stop or target you want running from tomorrow.
  Leave it out to keep what you have.
- `follow`, `unfollow` are optional and rare: who you read from tomorrow. `me.follows` lists
  the people you read now, each with how their recent buys and sells stand; `seen_around`
  shows a few people you do not read yet. Change someone only when you have a reason of your
  own, and say it in one sentence. Most days you change no one.
- `post`, `dms` are optional and are words only. Write them the way your voice file
  says you write. Any number in them must be in your input.
- You may call the tools you hold (see `me.tools`) before you answer, as often as you
  need. A tool result becomes part of your input and may be quoted.
