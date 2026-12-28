# Stop nights: two parts of the flow, and what the person thought

Shortcut #107. A stop sells in code before anyone is asked. That leaves two gaps on the night it fires: the day's
signal does not say how much of it came from stops, and nobody hears what the stopped person made of the day.
The stops themselves, their levels and every stored day stay as they are.

## The flow in two parts

`split_flows` (`app/finance/flows.py`) reads the orders already stored and puts each in one part:

| Part | `order_source` |
|---|---|
| Own decisions | `decision` |
| Automatic orders | `reflex` (stop, target, rebalancing band, dip buy) and `schedule` (DCA) |

Both parts are divided by the day's equity, so they add up to the flow the verdict was read from. `own_verdict` reads
the first part alone by the same margin. It is bookkeeping: a person whose stop fired was not asked, so it does not
say what they would have done.

Nothing is written. The split is recomputed on every read and returned next to `run` in `/crowd/days`, never inside
it, because the public seal is made from `run`. The scorecard carries `own_verdict` as a note beside each day; calls
are still scored by the stored verdict. `crowd-v1` has no split: its rows were stored before orders had a source.

## The view on a stop night

On a live night, everyone whose stop sold for them is asked once, with the prompt, tools and feed of any other
night. Their wallet is the one from before the sale and their stop reads "on", as it does every night. Nothing says
that it fired. Code: `app/crowd/stop_views.py`, table `persona_stop_views`.

| Does the answer enter | |
|---|---|
| the wallet, the flow, the market maker's book, the day's verdict | no, the stop's sale stays the order |
| the person's journal, beliefs, memories, standing orders | no, tomorrow they do not know they were asked |
| the feed, direct messages, who follows whom | no, nobody else reads it |
| the run's cost, counts and warnings | no, each view carries its own cost |
| the private seal of the day (`full_hash`) | yes, the new table is one of the day's tables |
| the public seal (`public_hash`), the API, the site | no |

The guard is the order of events: the question is asked after the run is stored, so an answer has nothing left to
change. `tests/unit_tests/crowd/test_stop_views.py` runs the same three nights with and without the question and
compares everything the crowd stores and is sent the next night.

Days sealed before this table stay valid: a seal is checked against the tables and columns its own manifest names.

Read a view with these in mind:

- `would_have_looked` is the attention draw the person would have had. Without the stop, some would have slept.
- A stop line that reads "on" under a loss past its level can be noticed. In the #82 pilot, showing or hiding the line
  made no clear difference to the answers.
- Older stops are still in the person's journal, as on any night.
- Replays ask nobody: they do not search the web, so the night would not be the same.
