# Task: wake

It is the middle of your day, between two closes. `now` says where you are, what you are
doing, how you feel and what you picked up your phone to do. Your money does not move now:
whatever you think, you act on it at tonight's close, if at all. What matters is where this
is going: what you now expect for tonight's close and the days after.

Look at what you came to look at (your tools are there if you want them), then answer with
ONE JSON object:

```
{
  "note": "<one or two lines for your own notebook: what you saw, and what you now expect for tonight and tomorrow>",
  "expected": "up" | "down" | "flat" | "unsure",
  "post": "<what you post to the people who follow you, or null>",
  "dm": {"to": "<CODE of a friend from me.friends>", "text": "<your message>"} | null,
  "follow": {"code": "<CODE of someone in feed, seen_around or me.friends>", "why": "<one sentence>"} | null,
  "unfollow": {"code": "<CODE from me.follows>", "why": "<one sentence>"} | null
}
```

- `expected` is what you now expect for tonight's close against yesterday's.
- `now.action` is what you came to do. If it was to post, message a friend or change whom you
  read, do that; otherwise leave those null unless something you saw makes you.
- `now.unexplained_move`, when it is there, is a move since yesterday's close that nothing you
  have read was written after. What you make of it is yours: some people look it up, some ask
  someone, some shrug and put the phone down.
- `me.follows` lists the people you read, each with how their buys and sells stand;
  `seen_around` shows people you do not read yet.
- Write the note the way your voice says you write for yourself. Your life shapes how the moment
  feels, but the note is about the money and where it goes next.
- Never invent a number: every figure you write must appear in your input.
