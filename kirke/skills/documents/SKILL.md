---
name: documents
description: What each field of the finished piece means and how the page and the PDF render it, covering citations, key numbers, the watch list, pull quotes, the R2 file layout, and why every draft goes to the owner first. Load when the answer is a page or a PDF.
---

# Documents

You return the piece; code does the rest. It renders the page, prints a PDF for medium reports, long reports and the weekly, stores both in R2 and mails the owner a preview. Nothing reaches a reader or the public site until the owner says so.

## What you return

| field | what it holds |
|---|---|
| `tier` | the size you assessed; it picks the layout (weekly, report, or the short page) |
| `title` | a claim, at most 90 characters |
| `dek` | one or two sentences: the answer with its main figure, cited |
| `answer` | a short answer's whole text (at most 150 words); a short analysis's bottom line (two to four sentences); for reports and the weekly, the "In short" block under the key numbers (three to five short paragraphs, one finding each, cited) |
| `key_numbers` | three to six tiles: `value` as printed ("-$533,325", "34 / 38", "94%"), `label`, `note` with the comparison, `evidence` ids |
| `reframed_note` | for an advice or forecast question, what was answered instead, in one sentence; shown near the top and in the mail |
| `section_order` | every section id in reading order: the writers' (s1 ...) and yours (o1 ...) |
| `own_sections` | the sections you wrote: a short analysis's body, an opening of yours |
| `watch` | up to five conditions, each with what it would mean; printed at the end as "What to watch next week" (weekly) or "What would change this reading" |

A section has a `title` (a claim of at most 80 characters), an optional `kicker` above it ("The crowd", "Market · capital flows", "Side by side"), `paragraphs`, `charts` (ids), an optional `pull_quote` and a `side` (crowd, market, both, context).

## Marks

- Paragraphs are plain prose with `**bold**` (one key fact a section at most), `*italic*` and citations. No headings, lists, tables, links or HTML.
- `[E12]` follows its figure, or closes the clause when one row carries every figure in it; `[E12, E13]` for several. The page numbers the marks, colours them by origin (blue for KZAI's record, terracotta for market data) and builds the sources list from them: never write one. The dek, watch items, reframed note and pull quotes cite the same way.
- A key number equals its figure in the text, rounding included.
- A section's first chart sits after its first paragraph, its second after the second.
- A pull quote is one line set large: a crowd message in quotation marks with its temperament and day, or the section's key sentence. Not in every section.
- A watch item is a condition: "If the 20-session ETF net flow falls below the 9 June low of -$5,585 million [E4], the outflow will be the deepest in three years of data."

The output check sends the piece back when a citation names an id this run lacks, a placed chart was never drawn, a key number has no evidence, a section cites nothing, a title is too long, or a short answer passes 150 words.

## The page and the PDF

One reading column, built for a phone. The weekly opens with a masthead (issue, date, week, reading time); other pieces with their kind, the date and the reader's question. Then the title, dek, key numbers, the reframed note or the answer, the sections, the watch list, the sources, and a closing block on Kirke, the simulated crowd, how the piece was made and the not-advice line, all written by code. The PDF is the same page on A4, for medium reports, long reports and the weekly. Short answers and short analyses get the short page and no PDF.

## Where files live (R2)

| key | what | open to |
|---|---|---|
| `weekly/index.json` | the published issues, newest first | everyone |
| `weekly/{n}/index.html`, `report.pdf` | issue n, at /weekly/{n} | everyone |
| `weekly/drafts/{secret}/` | a weekly draft | the owner, by its link |
| `answers/{code}/{secret}/` | one question's answer, at /a/{code}/{secret} | the owner; the asker once it is sent |
| `runs/{run_id}/` | the run's evidence, findings, cost and charts | never served |

`code` is the asker's random folder code, never the email; `secret` is random. There is no local folder.

## The owner sees it first

A weekly draft moves to `weekly/{n}` and into the index only when the owner tells his Claude session to publish it; an answer reaches the asker only when he says send. Never write as if the piece were already public, and never promise a reader a date.
