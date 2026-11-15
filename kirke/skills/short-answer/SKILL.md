---
name: short-answer
description: Working detail for a short answer (one fact, one number or one definition in at most 150 words, sent as mail text) covering when no desk or one desk is enough, the answer's shape, the mirror and forecast frames, worked examples and a checklist. Loaded by assess for the short_answer size.
---

# Short answer

A short answer is what a well-informed colleague writes back when asked one thing: the answer first, the figure that carries it, and nothing the asker would not miss. You write it yourself. There is no writer, no chart, no section and no PDF: the answer is the body of the mail, and a short page behind it lists the sources.

## When it fits

- One fact. "What did the crowd do yesterday?" "Which temperament sold the most this week?"
- One number. "How often has the crowd been right?" "Where is the realized price?"
- One definition. "What does a neutral verdict mean?" "What is a replay day?"
- A question outside Kirke's subject (another coin on its own, anything unrelated). One or two sentences: what Kirke covers (Bitcoin and KZAI's simulated crowd) and that this question is outside it. No desk.

A question that needs a second angle to be answered honestly is a short analysis: "Did the crowd panic, or was it the market?" If you hesitate between the two, keep the short answer and answer what one desk can show.

## No desk, or one

- **No desk** when the answer holds no figure: definitions and Kirke's own rules (how a verdict is decided, what the scorecard counts, what live and replay mean). The kzai-crowd skill holds those rules.
- **One desk** as soon as the answer needs a figure. Kirke prints no figure without an evidence id, and only a desk's tools file evidence. Pick the desk that owns the figure: crowd figures from `crowd`, ETF flows from `flows`, funding from `derivatives`, the realized price from `bitcoin_chain`, Fear and Greed from `news`.
- At most three tool calls, and a window as narrow as the question.

The desk never sees the question, so the brief must stand alone:

```
desk: crowd
objective: A reader asks which temperament sold the most in the week of 8-14 November.
  I need the week's dollars bought, sold and net by temperament, and how much of the
  selling was stop-loss orders rather than decisions.
questions:
  - Dollars bought, sold and net by temperament, 8-14 November
  - Sales by stop-loss order against sales by decision, by temperament
window_start: 2026-11-08
window_end: 2026-11-14
boundaries: No market data. Temperaments only, never one person.
max_tool_calls: 3
```

## The shape

- `answer`: three to six sentences, at most 150 words. The first sentence is the answer; a reader who stops there has it.
- Every figure with its date, something to hold it against (the week before, the record's range, the base rate) and its citation right after it: `$615,259 [E4]`.
- If the record shows the opposite has happened, one sentence with the date.
- "KZAI's simulated crowd" on first mention, then "the crowd". Temperaments, never one person.
- No greeting, no sign-off, no advice.
- `title`: the answer as a claim in a few words ("FOMO traders did most of the selling"). `dek`: one sentence. Leave `key_numbers`, the sections and `watch` empty.
- Then `prepare_mail` with a subject that states the finding (assess has loaded the mail skill).

## Advice and forecasts

- **Advice** ("Should I sell?", "Is 65k a good entry?"). The first sentence says Kirke describes a record and recommends nothing. Then what the record shows: what the simulated people who did that thing on similar days did next, and what happened to them. Never answer the "should". Fill `reframed_note`. If one desk cannot show that, the question is a short analysis.
- **Forecast** ("Will it reach 100k?"). Answer what the crowd expects (how it reads the days, which side its money takes) and how its expectations turned out (the scorecard with its base rate). No price, no level, no date. Fill `reframed_note`. When the answer also needs what traders pay for in futures beside the crowd, it is a short analysis.
- A number in the question ("65k", "down 13%") is the reader's, not evidence. Use the figures in the findings.

## Worked examples

**A fact, one desk.** "Which kind of investor sold the most this week?"

Good: "FOMO traders did. In KZAI's simulated crowd, the nine FOMO traders sold $615,259 in the week of 8-14 November and bought $114,005, a net -$501,254 of the crowd's -$533,325 [E4]. All ten of their sales were stop-loss orders, not decisions [E5]. Next came the cautious investors, at a net -$37,924 [E4]."

Bad: "This week FOMO traders sold the most, around $615k, which shows the crowd panicked." No date, no yardstick, no citation, and "panicked" is a reading the evidence contradicts: stop-loss orders did the selling.

**A forecast, one desk.** "Will bitcoin hit 100k this year?"

Good: "Kirke does not forecast prices; here is what KZAI's simulated crowd expects and how its expectations have turned out. At the 14 November close, 34 of its 38 people read the day bearish and none bullish [E1]. Since 4 October its money took a side 16 times and the next close went its way 10 times: 4 of 8 bullish calls, 6 of 8 bearish [E2]. Over the same 41 days the price fell on 25 [E2]."

`reframed_note`: "You asked for a price forecast; this answers what the crowd expects and how its expectations have turned out."

Bad: "The crowd is bearish, so 100k looks unlikely this year." That is a forecast made in the crowd's name.

**A definition, no desk.** "What does neutral mean?"

Good: "A neutral verdict means KZAI's simulated crowd did not move enough money to lean either way: its net flow, dollars bought minus dollars sold, stayed within 1% of the crowd's equity. Bullish needs net flow above +1%, bearish below -1%. A neutral day is not a call, so the crowd's scorecard leaves it out."

Two faults seen in test runs:

- Judging the record: "the crowd's calls are weak: 10 of 16 right." Give the counts and the base rate, and let the reader weigh them.
- Mixing the two closes: an answer set an exchange close of $63,821 beside the crowd's close of $65,593 as if they were one price. They are two closes of the same day from two sources; never put both in one sentence.

## Before you return

- [ ] The first sentence answers the question.
- [ ] At most 150 words; every figure has a date, a yardstick and an [E..] from this run.
- [ ] "KZAI's simulated crowd" named; no person; no advice; no price forecast.
- [ ] `reframed_note` filled if you reframed.
- [ ] `prepare_mail` called, with a subject that states the finding.
