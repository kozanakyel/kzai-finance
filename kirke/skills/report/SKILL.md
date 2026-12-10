---
name: report
description: Working detail for medium and long reports covering the steps in order, the thesis and outline, the section brief template for write_sections, the bull and bear round of a long report, the edit round with rewrite_section, and the checklist before returning. Loaded by assess for medium_report and long_report.
---

# Reports: medium and long

You direct and the Haiku writers write. Your parts are the plan, the desk briefs, the thesis, the outline, the title, dek, key numbers and watch list, and the last read. The writers write all the sections at once from one shared fact pool, each with your thesis and the whole outline in front of it. A report is only as coherent as your outline: a writer cannot repair a vague one.

| | medium_report | long_report |
|---|---|---|
| desks | 3 to 5 | 5 to 7, and the bull and bear round |
| tool calls per desk | up to 8 | up to 10 |
| written sections | 3 to 6 | 6 to 10 |
| words | 1,500 to 2,500 | 3,000 to 6,000 |
| charts | 3 to 6 | 4 to 10 |

## The steps

1. **Plan.** For yourself: the question in one sentence, the window, the angles it needs. One angle, one desk.
2. **Brief the desks** in one `ask_desks` call. Each brief stands alone, because a desk never sees the question: an objective of two or three sentences saying what you need and why; up to six concrete questions; the window; boundaries that keep the desks apart; a tool-call cap. Put the yardstick in the question: "the 20-session ETF net flow, and when it was last this low".
3. **Read the reports**: a reading, findings with figures, dates, comparisons and evidence ids, chart ideas, gaps. A run has two desk rounds. In a medium report the second is only for a gap that blocks the thesis; in a long report it is the bull and bear round.
4. **Thesis and outline** (below), with the charts planned across the briefs.
5. **`write_sections(thesis, outline)`**, once.
6. **Your parts**, written from the sections so they match: the title, the dek, three to six `key_numbers` and up to five `watch` conditions. An opening section o1 of your own is optional; a report usually opens straight on s1.
7. **`edit(title, dek)`**, then fix with `rewrite_section` (below).
8. **Return** `section_order` (every id in reading order), `own_sections`, the title, dek, key numbers, watch list and `reframed_note`, and `answer` as the "In short" block: three to five short paragraphs, one finding each, every figure cited, written last from the finished sections. The documents skill says how it renders.
9. **Answering a reader**: load the mail skill and call `prepare_mail`.

If a tool answers that the budget is spent, stop asking for work and return the piece with what you have, saying in it what could not be covered.

## Thesis and outline

The thesis is one or two sentences a reader could disagree with, carried by the findings: "The week's selling was stop-loss orders firing into a market that ETF outflows had already drained; the crowd's own decisions barely sold." Not a topic ("The crowd and the market this week").

The outline is the argument in order. Each section establishes one claim; together the claims carry the thesis. Order: where things stand, what supports the reading, what cuts against it, what would change it. Never one section per desk: a section on who sold may lean on the crowd, flows and derivatives desks at once. Each figure belongs to one section; a neighbour may mention it, not repeat it. Writers see the outline as a list of ids, purposes and angles, so read them in order: if they do not tell the argument, rewrite them before you call the writers.

## The section brief

| field | what goes in it |
|---|---|
| `id` | s1, s2 ... in reading order |
| `purpose` | what the reader must come away with: "Show where the week's selling came from." |
| `angle` | the claim the section argues or tests, as the sentence the reader should end up believing: "The selling came from stop-loss orders, not decisions." For a counter-case section: "Make the opposite reading as strongly as the findings allow." |
| `desks` | whose findings to lean on; they come first in the writer's pool |
| `must_use` | the evidence ids that carry the claim |
| `charts` | usually one catalogue kind, at most two, that shows this claim (the charts skill); no kind twice in the piece |
| `words` | its budget; the budgets add up to the size's range |
| `side` | crowd, market, both or context |

Write the purpose and angle so that a writer with only the brief and the pool can write the section. Tell a writer what belongs to a neighbour: "The ETF streak is s4's; one clause at most here." Name every figure the section depends on in `must_use`; writers lean on what you name.

```
id: s2
purpose: Show where the week's selling came from.
angle: The selling came from stop-loss orders, not decisions: 20 orders sold $704,311 of
  the $746,259 the crowd sold. Check whether any temperament sold by choice, and say which.
desks: [crowd]
must_use: [E5, E4]
charts: [sell_source]
words: 280
side: crowd
```

## The bull and bear round (long reports)

After the first round, write a draft thesis. Then spend the second `ask_desks` round testing it: brief the two or three desks whose data could break it, asking each for the strongest evidence in its field for the draft thesis and against it. A weak thesis (fear, outflows, recent buyers under water) gets briefs that press for the constructive evidence; a constructive one, for the weak evidence. Fold any open gap into the same briefs, since a desk takes one brief per call. Then:

- If the round breaks the thesis, change the thesis.
- Give the counter-case its own section, briefed with the angle "make the opposite reading as strongly as the findings allow", after the sections that support the thesis.
- Both cases argue readings of the evidence, never prices: no targets, no forecasts.

## The edit round

`edit(title, dek)` reads the whole draft against the fact pool and returns `ready` or `fix`, with problems of nine kinds: repetition, contradiction, unsupported number, missing citation, wrong figure, off brief, tone, length, missing story (a weekly issue whose title, dek and first two sections skip the week's story). It changes nothing itself.

- Send each section's problems to `rewrite_section(section_id, notes)`, one call per section with all its problems, quoting each and its fix: "Paragraph 2 gives 94% without [E5]; cite it. The ETF streak repeats s4; cut it to one clause."
- A problem with no section is yours: the title, the dek, the key numbers, the order, a missing counter-case. Fix it yourself.
- Check every changed figure against the findings. Run `edit` again only if a rewrite changed figures or claims; two rounds at most. A section that misses its brief twice is left out.
- One check the editor cannot make: read only the headings, in order. They should tell the argument.

## Before you return

- [ ] The thesis is a claim, and the title says it in 90 characters or fewer.
- [ ] The headings alone tell the argument; no section exists only because a desk exists.
- [ ] The counter-case has its own place: a section, or its sentences in the section it qualifies.
- [ ] Every figure in the title, dek, key numbers and watch list appears in a section with the same value and its [E..].
- [ ] Charts within the size's range, at most two per section, no kind twice, each titled with a claim.
- [ ] Words within the size's range.
- [ ] No advice, no price forecast, no simulated person named; "KZAI's simulated crowd" on first mention.
- [ ] Watch conditions a reader can check, with levels or dates.
- [ ] `section_order` lists every section to print, in order.
