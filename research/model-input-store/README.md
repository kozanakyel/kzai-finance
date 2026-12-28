# Keeping what the model really received

Design and prototype for Shortcut #71. **Nothing here runs in the live crowd**: no migration, no deploy
file and no code under `kzai/` was changed.

## The gap

`persona_days.input_hash` proves that a user message is the one that was sent. It cannot give the message
back, and it does not cover the system prompt, the settings, the tool turns or a correction turn.
Langfuse holds the user message for 30 days on our plan and never receives the system prompt.

## What is recorded

A hook on the HTTP client keeps the **request body as it leaves the machine**, below PydanticAI and the
provider SDKs. Nothing is rebuilt from code afterwards. One row per request, in order:

| | Field |
|---|---|
| Whose | `run_id`, `experiment_id` + `arm` (empty for the live crowd), person, coin, day, task, `prompt_version`, git commit |
| Sent | the whole body: system prompt, messages, tool definitions; `settings` = every other key in it (max_tokens, effort, caching) |
| Which step | `first`, `tool_turn`, `repair`, `retry` (the SDK sent it again), `backup` (DeepSeek) |
| Came back | HTTP status, the model that answered, the provider's request id, the whole answer |
| Proof | SHA-256 of the body, the system prompt, the first user message and the answer |

`input_hash` is copied next to the hash of the recorded user message, so old and new records join on it.
No existing hash, seal or row is changed.

Bodies are cut where text repeats (layers of the system prompt, newspaper pages) and each piece is stored
once under its hash. The cuts are positions in the raw bytes, so joining the pieces always gives the body back;
reading checks it against its hash.

## Where: three options

Measured by replaying the 211 real decisions of 23 and 24 December 2026 (`measure.py`):
about 8 MB a night leaves the machine; zipped one by one that is 2.9 MB, with repeated pieces stored once
**1.8 MB**, so about **0.7 GB a year** for the three coins. Saving a night takes 0.7 seconds.

| | Own database in our Postgres (recommended) | R2 files + pointer | Langfuse |
|---|---|---|---|
| Who can read | the database owner only | whoever holds the bucket key | everyone in the Langfuse project, and Langfuse |
| Kept for | as long as we want | as long as we want | 30 days free, 90 days $29/month, 3 years $199/month |
| Extra cost | $0 (89 GB free on the disk) | $0 (10 GB free, then $0.0185 per GB-month) | see above |
| Weak side | grows the nightly backup | second system and key; a pointer can lose its file | the exact bytes and settings still need our own hook |

Prices read on 28 December 2026: [Langfuse](https://langfuse.com/pricing), [R2](https://developers.cloudflare.com/r2/pricing/).

The backup job keeps about eight nightly dumps, so after a year these inputs would use about 5 to 6 GB of R2.

## Who can read it

- **Can:** whoever is root on the server or holds the database owner's password, and whoever can read the
  private backup bucket. That includes the deploy key and any agent given SSH access.
- **Cannot:** the public API, the site, the MCP server, any other database role, `refresh_local_db.sh` (it
  copies `kzai` only), Langfuse, this public repository.
- A new table inside `kzai` would not do: the API's role may read every new table there. The test shows both
  roles reading it there and being refused here.

## What must never be in it

- **Keys, tokens, passwords.** Headers are not read, and that is where keys travel. Each body is also searched
  for every secret the process holds and for common key shapes. On a match no text is kept, only the hash
  and the reason.
- **Text of real private people.** The 38 are invented and no visitor text enters a decision.
- **It does hold other people's writing:** newspaper pages and web search results are part of the input.
  They are already stored in `kzai`. This copy is for checking and repeating experiments, never for publishing.

## How long

Proposal: no automatic deletion, because an experiment may be repeated years later and the size is small.
`delete_content` removes the text of chosen calls; the row, its hashes and the reason stay. The deleted text
leaves the backups after about eight days.

## When storing fails

Requests are held in memory and written once, after the last model call, in one transaction with a time limit.
A failure becomes a warning on the run and the day goes on; a broken recorder does not stop a call either.
What is lost then: that night's inputs. If the process dies before the write they are lost too, as the
decisions themselves are today.

## What the fixed example shows

`tests/` runs the real decide agent on one invented day against a local server that writes down the bytes it
receives. The store must return exactly those bytes.

| Checked | |
|---|---|
| Overload and retry, tool turn, wrong answer and correction, backup model | bytes identical |
| System prompt, max_tokens, effort, tool definitions | in the record |
| `input_hash` = SHA-256 of the recorded first user message | yes |
| 38 calls at once | none mixed |
| Database down, database silent, recorder broken, no answer from the provider | the decision or the usual flagged HOLD stands |
| A key inside a text | text withheld |
| A changed or missing piece | reading refuses |

The correction turn exists in `PersonaAgent`, but nothing triggers it in the live crowd since answers stopped
being checked. The example uses a service that does check.

The replay of the 211 real decisions also came back identical, and every `input_hash` matched. Its system
prompts were rebuilt for their size, so it says nothing about what those nights' system prompts were.

    python -m pytest            # needs kzai's requirements and a local Postgres (initdb); no paid call, ~20 s

## If it is built

1. `persona_agent.py`: give both providers the recording HTTP client.
2. `agent.py`: open a recording around each decision.
3. `chain.py`: choose `run_id` before the calls, save the inputs just before the run is stored, add any warning
   to the run (warnings are public: say only that inputs are missing, not why).
4. Server: create the database, add its address to `.env` and to `BACKUP_TARGETS`. No address = recording off.
5. After the first night: compare the number of decisions with a stored input to the number of calls made.

Only close-of-day decisions at first. Wake-ups, talk and Sunday notes go through the same client and can be
added later.
