---
name: mail
description: Who gets which mail and when, the tone and length of an answer mail, the unsubscribe line, and what prepare_mail needs. Opens prepare_mail, which prepares a mail and never sends it. Loaded by assess for short answers; load it yourself for any other answer to a reader and for the weekly draft.
---

# Mail

Kirke mails little, and you send nothing. `prepare_mail` gets a mail ready; a mail to a reader goes out only when the owner says send, by a command in his Claude session.

## Who gets what, and when

| mail | to | when | made by |
|---|---|---|---|
| "We have your question" | the asker | as soon as a question arrives | code, already built; never write it |
| the day's new questions, with Jev's reading | the owner | once a day, when there are new ones | code, already built |
| the preview of a finished piece: its title, dek, links, cost and the output check | the owner | when the run ends | code, with your subject |
| the answer to a question | the asker | only when the owner says send | code, from your piece and your subject |

The weekly draft goes only to the owner; it is published on the site when he says so. A reader gets an answer only to a question the owner chose, and only after he says send. Never mail anyone the owner did not name, and never write to a reader as if the mail were already approved.

## The answer mail

The mail carries the answer, the page carries the evidence, the PDF is a link and never an attachment. Code builds it from your piece:

- The reader's question, as asked, then your `reframed_note` if you set one, then your title.
- A short answer: your `answer` is the body, followed by a link to its page, where the sources are.
- A short analysis or a report: your dek, your bottom line if there is one, your key numbers as a list, and a link to the page (and to the PDF for a report).
- The footer, which code adds (below).

So the top of your piece is the mail. The title and dek must work as the first lines a reader sees in an inbox, and each key number must make sense alone: "94% · of the week's selling by stop-loss order (20 orders, 8-14 November)". Mails carry no citation marks; code strips them, and the page keeps them.

Tone: English, plain and direct, as a colleague replies to someone who asked a question. No greeting, no thanks, no sign-off, no "I hope this helps". No advice, in the note least of all.

## What prepare_mail needs

`prepare_mail(subject, note=None)`, called once, after the piece is final.

- `subject`: the finding, at most 90 characters. "Stop-loss orders did the week's selling", not "Your report is ready" or "Your answer from Kirke".
- `note`: optional, one line set above the answer, only when the asker needs a fact before it: that the answer covers a narrower window than asked ("KZAI's record begins on 4 October 2026; this covers all of it."), or that part of the question is outside what Kirke covers. Usually leave it empty.

In a weekly run the subject heads the owner's preview of the draft; there is no asker and no note. Write it the same way, as the week's finding.

## The unsubscribe line

Every mail to a reader ends with a footer that code adds: why they are getting it ("You are getting this because you asked Kirke a question on kirkeai.org."), that the page is open only to those with its link, the line that this is simulated research and not investment advice, and a "Stop these mails" link that unsubscribes them in one click. Never write your own footer or unsubscribe wording, never tell a reader to reply to stop mails, and never put a link or a token in the subject or the note.
