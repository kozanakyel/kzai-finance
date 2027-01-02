# kzai.org — Watch the crowd

The public site for KZAI Finance: a simulated crowd of investors with wallets,
memories and opinions trades one market on paper every day, talks it over, and
this site shows what they did, what they said, how the record scores so far,
and who those people are. Every live number is read from the record's
read-only API (`https://api.kzai.org`, schema at `/docs`); constants are
allowed only for history (the post-mortem numbers), the 30-day credibility
floor and the names of the populations that have run, and all are labelled as
such. Head counts are never typed: the crowd is whatever `/crowd/people`
returns.

React 19 + Vite 6 + Tailwind 4 + react-router 7, served by a Cloudflare Worker
(`kzai-site`) and deployed by `.github/workflows/deploy-kzai-site.yml` (repo root) when
`kzai-site/` changes on `main`.

## Pages

| Route         | Reads                                   | Shows                                                                                   |
| :------------ | :-------------------------------------- | :-------------------------------------------------------------------------------------- |
| `/`           | `/crowd/latest`, `/crowd/days/{newest}`, `/newspaper/{newest}`, `/crowd/record` | six sections, in this order: the day's headline with the 38 investors as a circle; tomorrow's outlook, today's trades and net capital flow, each on its own (“No trades today” only when the stored orders say so, a gap is named as a gap); net flow over the last 30 closes with the threshold comparison folded; the day's paper beside up to three investors' stored reasons, unchanged, each naming the paper section it cites; the latest study; the method in short with the record line, a link to `/record#simple-rules` and the way into every page. Everything else lives on its own page |
| `/today`      | `/crowd/record` (dates), `/crowd/days/{date}`, `/crowd/tool-calls/{date}`, `/newspaper/{date}`, `/anchors` | one stored day: verdict with belief, its Bitcoin seal (block, how long before its outcome, the proof), flows, who moved, the day's messages by round, one row per person with evidence and tool calls, a front-page teaser of the paper. `?person=CODE` follows one person instead, a day at a time (the name lists everyone in the crowd): what they saw, expected, wanted and what happened, with who placed the trade (`src/lib/decisionTrail.ts`); a missing answer reads “not asked” or “unknown”, never a guess |
| `/newspaper`  | `/crowd/record` (dates), `/newspaper/{date}`, `/crowd/days/{date}`, `/crowd/people` | "The Morning Paper": one stored paper laid out as a front page. Sections in the order of how many people quoted them as evidence; headlines are each section's own first line or sentence; the most-quoted sentence marked; margin notes are the readers' stored reasons (traders first); a dot strip of who read each section in full or by headline; said vs did; back issues. The Morning Paper is numbered from 2026-11-09 (No. 1), when the paper became a global edition with a front page; earlier days print as "wire briefings", their short notes as stored, listed under "Before the paper". `?date=` and `?population=` as on `/today` |
| `/record`     | `/crowd/record`, `/crowd/days/{date}` (the replay → live boundary only), `/anchors`, `/anchors/{date}/proof` | the record as one sentence with four numbers, the crowd beside always “down” on its call days, always “neutral” on all days and a passive wallet with its average coin share, live and replayed days apart (`SimpleRules`, counted in `src/lib/baselines.ts`; the wallet is `record.exposure`), crowd vs holding by day (replayed days shaded when the boundary checks out, hover or arrow keys for a day, table view), the market-maker book, cohorts ranked against holding with the full tables folded, correlations in plain words, model line, scoring rules folded, Sealed on Bitcoin (every stored day's fingerprint chained and timestamped on Bitcoin: one square per day, its block, how long before its outcome, the `.ots` proof, how to check it), how the record is kept, archive links at the foot |
| `/population` | `/crowd/people`, `/crowd/record`, `/crowd/latest`, `/crowd/days/{newest}` | the crowd on its latest stored day as a graph, then its make-up only, never one person's life, rules or words: heads against money by temperament, sub-type counts, loss tolerance / patience / leverage as unlabelled dots, follows counted temperament by temperament, evening groups, mood, coins vs cash and position P&L across the crowd |
| `/how-it-works` | `src/data/howItWorks`, the drawings in `components/diagrams/BeliefFigure` | the lasting method, in illustrations and without today's numbers: how a belief becomes a crowd (opening), then five steps, each with one drawing and one study: lives, one real world, following the belief, the same moment with one thing changed, every answer published; what it cannot tell us, where the numbers are (`#record`), first questions (`#questions`) (`/technology` redirects here) |
| `/kirke`      | `/crowd/latest`, `/crowd/days/{newest}`, `/newspaper/{newest}`, `/crowd/record`, `/crowd/people`, `/crowd/scorecard` | Kirke & MCP: what an agent can read from KZAI, the ways in (mcp.kzai.org, the API, the skill file) and where Kirke stands; KZAI, Kirke and Tiresias side by side (`#family`); nothing about any one person's life, rules or words |
| `/research`  | `/crowd/record?population=` for each crowd | every version of the crowd side by side (the first from its paper, the rest from the record today): what it was, money against holding, direction against always-neutral, its lesson; the four papers with two-sentence briefs and PDFs; what actually worked; the log one line per step |

Old paths are 301 redirects in `public/_redirects` (`/technology` → `/how-it-works`, `/history` and `/science`
→ `/research`, `/tiresias` → `/kirke#fit`, `/ask` → `https://kirkeai.org/#ask`,
and others). `public/robots.txt` allows every crawler, AI crawlers named;
`public/llms.txt` is the plain-text summary for agents. The prerender step puts
schema.org Organization and WebSite JSON-LD in every page's head and adds its
sha256 to the CSP's `script-src` in `dist/_headers`.

## Populations

The API serves more than one crowd. Without `?population=` a request resolves
to the newest population with stored runs, and the site never names that
default; every page prints the population the response came back with. With
`?population=btc-v1` on `/today`, `/record` or `/people` the page shows that
crowd instead (the hook `usePopulation` threads the parameter onto every API
path and keeps it on in-site links), and the badge says the URL pinned it. The
footer and the Record page link each population on record. A population with
no stored day yet renders its 404 reason where the numbers would be.

The plan 019 keys (`asleep`, `round`, `order_source`, `read`, `conviction`,
`evidence`, messages, beliefs, tool calls, `belief_line`) are
null or empty on the checklist population `btc-v1`; the pages render that as
"no judgement" / `n/a`, never as zero or neutral.

## Hosting and the record proxy

`wrangler.jsonc` serves `./dist` as static assets with a 404 fallback.
`worker/index.ts` handles the homepage `/` and `/api/*` (`run_worker_first`). The browser never holds the API key: the Worker
allowlists the endpoints the site reads, the anchor chain and each day's proof file included (the proof passes through byte for byte as a `.ots` download) (and the `symbol`, `population`,
`start`, `end` query parameters), adds `Authorization: Bearer ${KZAI_API_KEY}`
server-side, forwards the upstream status and (for person-list paths) a body
whose person rows are cut to the fields the pages draw — every other field,
notably the `run` object on `/crowd/days`, stays byte-for-byte so whole floats
keep the `0.0` / `10.0` spelling `public_hash` needs — and keeps successful
answers in Cloudflare's edge cache for five minutes, so one upstream call per
path serves every visitor.

| Variable        | Value                    | Where                                                          |
| :-------------- | :----------------------- | :------------------------------------------------------------- |
| `KZAI_API_KEY`  | the read-only bearer key | Worker `kzai-site` → Settings → Variables and secrets (secret) |
| `KZAI_API_BASE` | `https://api.kzai.org`   | `vars` in `wrangler.jsonc`                                     |

Neither has a `VITE_` prefix, so Vite never inlines them into the bundle.
`grep -r "kzai_" dist/` must stay empty. A `wrangler deploy` keeps the secret;
set or rotate it with `npx wrangler secret put KZAI_API_KEY` or the dashboard.

Custom domains `kzai.org` and `www.kzai.org` are attached to the Worker
(Domains tab); `api.kzai.org` is a plain DNS-only A record to the API server
and does not pass through the Worker.

## Local development

Node 22. The commands are the same on Linux, macOS and Windows.

```bash
npm install
npm run dev               # Vite; /api/* is proxied to the API with KZAI_API_KEY from the repo's root .env
npm run preview:worker    # build, then run the real Worker locally (it reads the root .env too)
```

There is no `.env` in this folder: the site reads `KZAI_API_KEY` and `KZAI_API_BASE` from the
one `.env` at the repo root, which is gitignored. `npm run build` and `npm run lint` must
be clean before a commit; `deploy-kzai-site.yml` builds and deploys every push to
`main` that changes `kzai-site/` (`npm run build`, then `npx wrangler deploy`), and its log
is under the repo's Actions tab.

## Rules the site keeps

- No number about the present is typed by hand — not even the head count.
- Every rate travels with its denominator; null renders as `n/a`, never 0.
- Below 30 scored days the site says so, above the fold.
- Degraded beats fake: an API error prints its reason where the numbers would be.
- The retired six-agent chain is history, not present — it lives only on `/history`; the checklist crowd (`btc-v1`) is an archive, reachable by `?population=`.
- Words are published beside money and never counted as money: the belief line, pent-up demand and every quote carry an "opinion, not money" or "simulated" label.
- The disclaimer stays on every page that shows numbers.

*For informational purposes only. Not financial advice.*

## Publishing research

The home feature and the archive use the same date-sorted registry in
`src/data/publications.ts`. Reports keep their audit metadata in `src/data/paper.ts`.
For each new publication:

1. Keep the source, PDF and replication notes in the corresponding kzai/docs/paper folder.
2. Add reviewed, static article markup in src/research/<id>.html with unique h2 anchors,
   local figure links, MathML and a reference list. V1–III use Typst HTML exports and
   IV/IV.1 use Pandoc LaTeX exports. Check captions, citations and equation numbers
   against the published PDF. Never import user input or remote HTML into the reader.
3. Add the cover to public/research/<id>.webp and its small JPEG for Satori to
   scripts/covers/<id>.jpg. Keep the 540 × 401 ratio. Each archive link opens the article.
4. Run npm run build, check dist/research and dist/og, and check the mobile layout.
   The build generates sitemap entries and metadata and checks for missing local figures.

## Dated homepage counters

Build first, then run `npm run test:worker && npm run test:home`. The latter
checks the actual prerendered HTML slots. For each arena the scheduled Worker
reads latest and record together and accepts matching dates, symbols and
populations only. A failed arena keeps its previous date. The single KV value
contains three public summaries. The Worker selects the coin template, fills
the three text slots (closing date, days, returns) and seeds React with the same values. HTML is private and
not cached. The usual page requests revalidate in the background.

Rollout requires separate approval. Bind a dedicated HOME_STATS KV namespace
and enable the commented Cron trigger in wrangler.jsonc. Use a separate namespace
for staging. Run the scheduled handler against the official read-only API and
verify all three dates before switching homepage traffic. A 15-minute cadence
means six origin reads per tick plus KV propagation delay. Every home navigation
costs a Worker invocation and one KV read. Monitor failed ticks and stale dates.
Absent KV or a read failure leaves reserved cells until the browser reads the
record. No origin request blocks HTML. A single early summary fetch would avoid
the HTML Worker but still require client JS and a network round trip.

Mobile smoke check on a seeded preview: disable JS, load /, /?coin=eth and
/?coin=strk, check the closing date, outlook, trades, net flow and scored days.
Enable JS and compare after hydration, then block /api/*, change coins quickly,
and navigate back and forward. Check for hydration errors and card resizing at
320 and 390 CSS pixels. Repeat with empty KV and verify “Close pending”.

### Local measurement, Shortcut 88

Chromium mobile emulation, 390 × 844 CSS pixels, DPR 2. Alternate fresh
contexts on the base and candidate production builds (three visits each).
Replay the same public 2026-12-26 API responses with 300 ms delay per request,
and allow 20 ms on the candidate for the simulated KV lookup. Measure FCP
from the Paint Timing API. Observe the first DOM mutation with both the
expected trades and scored days. Report the later of that and FCP as a
readiness proxy. This does not prove the numbers were visible in the viewport.

| Median from navigation | Base | Candidate |
| --- | ---: | ---: |
| FCP | 704 ms | 740 ms |
| Correct values in DOM | 2831 ms | 394 ms |
| Ready no earlier than FCP | 2831 ms | 760 ms |
| Whole-page layout shift sum during observation | 0 | 0.0496 |

The strip starts around y=824 px, below the hero and research shelf. Its
height stayed 375 px at width 390 and 438 px at width 320 on the candidate
during switching, errors and empty state. Existing content higher on the
page can still shift. The numbers above use precomputed local Worker output,
not production KV latency. Separately tested the scheduled handler with local
Wrangler KV and replayed origin responses, then checked HTML, CSP and hydration
via the homepage. Re-measure cold and warm edge requests before rollout.

### Release checklist for the homepage Worker

- The site workflow deploys on matching pushes to main and manual dispatch.
  A dev merge alone does not publish a preview. The manual job also uses the
  production configuration. Run lint, worker, research and built-home tests
  before promotion, since the workflow currently only builds before deploy.
- Without a binding, or with an empty namespace, the homepage starts with
  “Close pending”. A successful client read fills the counters. If one endpoint
  fails, show only the other endpoint's validated figures and date. Never
  persist partial data. Mismatched dates cannot form a complete snapshot.
- After approval, use an isolated staging Worker and KV, with its own read-only
  credentials. Check empty, populated and failing API cases. For production,
  seed home-stats-v1 using the scheduled code with the production namespace
  before routing traffic, e.g. via an isolated writer without a public route.
  Verify each arena against the official latest and record dates. Allow for
  propagation. Hand off to a single active writer and confirm the first tick.
  The repository currently contains commented examples only, with no active
  namespace ID or trigger. The deploy workflow uploads secrets after deploy.
- Before release, record the previous Worker version, assets, bindings and
  triggers. To roll back, restore that version with its matching assets and
  routing, disable the new schedule and verify the prior API-driven homepage.
  Check triggers separately. Retain the namespace for investigation. Revert
  the release changes in Git before the next production deployment.

### Field Notes on the homepage

Deploy the additive KZAI record response (`equity.flow_ratios`, aligned to
`equity.dates`) and Kirke's dated Field Notes reader first. The Kirke nightly
outbox must be enabled for new editions. Provision only the scoped
`FIELD_NOTES_KEY` secret on the site Worker. Kirke derives this read token
as HMAC-SHA256 of the UTF-8 context `kzai.org/field-notes/read/v1` keyed by
its existing server bearer, encoded in lowercase hex. Rotate the scoped
token whenever the server bearer changes. Never give the Worker the server bearer. Configure the Worker variable `FIELD_NOTES_ORIGIN`
as the HTTPS origin of the protected reader, without a path or trailing slash.
No credentials go in browser builds. Leave the reader unconfigured to use
factual local copy. Existing mail records need no migration or backfill.

The existing 15-minute scheduled job updates the same HOME_STATS key.
Old snapshots still render their counters. A new close can arrive before
its edition. The scheduler retries missing sections on later ticks and
retains matching published notes. Never mix symbols, populations, closes or
run IDs. Only investor codes, action/outlook classes, direct-message endpoints,
public counts, chart series and display text are needed in addition to the
previous summary. Each projection also keeps the day's paper: up to three cited
sections and the coin news with their stored headline, the front-page story
the illustration is drawn from (its caption), and up to three
investors' published reasons, word for word, with the sections they cite. A
reason is tied to a section, never to one story in it. A close stored without
its paper is completed on a later tick. No mail, wallet data or message bodies
belong in KV.
The Worker renders the selected article from that projection, with at most
one cached fragment per market per warm isolate. Browser navigation uses the
other two projections while refreshing. A cold or missing KV still supports
the browser read path. No model is called by a visit or a KV refresh.

Run npm run build, npm run lint, npm run test:home, npm run test:worker and
npm run test:research. Before release, verify a full scheduled tick in an
isolated environment with the production-shaped reader, then check the raw
HTML and hydrated /, /?coin=eth and /?coin=strk against the dated records.
Compare mobile paint and Worker CPU with the existing release. Rolling back
the Worker is compatible with the additive snapshot and record fields.
