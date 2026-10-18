# Treg as the one gateway for search, news, X and YouTube

**Date:** 2026-10-18 · **Status:** stages 0 to 2 done. Stage 0 is the trial
(`scripts/treg_source_trial.py`), stage 1 the adapter (`infra/services/treg_service.py`),
and stage 2 the newspaper ladders (see "Stage 2" below). Stage 3, the persona search tool
and an X trial on the digest, is open. Total Treg spend for the day was $0.65, leaving a
balance of $10.35019.
**Question from the owner:** can Treg (treg.to) replace our separate provider keys? Can it
give us TinyFish as a free first option, with Treg's Tavily, Keenable, Exa, Perplexity and X
as fallbacks? Can it replace BrightData and the YouTube APIs, and the Anthropic or OpenAI
web search fallback? What are its rate limits and restrictions?

## What Treg is

Treg describes itself as "OpenRouter for agent tools". It is one HTTPS gateway and one
token for 113 providers and about 4,000 endpoints. It is built by the Superdesign team,
released as open source under AGPL, and is in early access.

| Item | Value |
| :--- | :--- |
| Base URL | `https://treg.to`; a catalog call is `{METHOD} /call/<endpoint-id>` |
| Auth | Header `X-Treg-Token: <org token>`; MCP at `/mcp/` takes `Authorization: Bearer` |
| Request and response | Query, body and path pass through unchanged; the upstream answer comes back verbatim |
| Price before a call | `GET /catalog/endpoints/<id>/access` returns `estimated_cost_usd` (free to call) |
| Charge after a call | Response header `X-Treg-Cost-Micro`, in micro-USD; it matched the balance to the micro |
| Balance | MCP tool `balance` or the `treg balance` CLI; there is no plain HTTP balance route |
| Billing | Prepaid balance at the provider's price, no markup; failed upstream calls are not charged |
| Own keys (BYOK) | A key registered in Treg always wins and is not metered (X through Treg's OAuth app is the exception) |
| Hard cap | `X-Treg-Route-Max-Cost: <usd>` refuses a call before any charge |
| Cache | A repeat of the same question costs 10% and may be served from the archive; `Cache-Control: no-cache` forces a live call |
| Routed tools | `treg.web.search`, `treg.web.search.news`, `treg.x.search.posts` pick a provider, fall back on errors or misses, and bill only the answer |

## Rate limits and restrictions

- **Concurrency:** Treg has no per-token or per-team limit. Upstream limits are relayed.
- **Retry codes:** `429 share_busy` and `503 treg_saturated` are unbilled and carry a retry hint.
- **Exhausted pools:** `503 provider_capacity_unavailable` means Treg's own account for that provider is out.
- **Response size:** answers above 8 MiB return `502 response_buffer_limit`, uncharged.
- **Low balance:** `402` with `balance_micro` and a `topup_url`.
- **Terms:** the service is "AS IS", with "nothing here is an SLA". Liability is capped at US$100.
- **Billing terms:** the terms state no refund policy for the prepaid balance and say nothing about expiry. Price changes are announced by email or in-app.
- **Logging:** every call is logged with member, tool, path, status and time. The terms do not say whether bodies are stored. The archive cache implies that answers are kept.

## Measured: one call per candidate (2026-10-18, query "bitcoin ETF flows")

| Endpoint (Treg id) | HTTP | Latency | Charged | Results | Freshness | Content |
| :--- | :---: | ---: | ---: | ---: | :--- | :--- |
| `tinyfish.web.search.news` | 200 | 1.6 s | $0 | 10 | 53 min to 1 day | ~150-char snippet, relative date ("1 hour ago") |
| `tinyfish.web.search.news` + `fetch={}` | 200 | 12.1 s | $0 | 10 | hours | full article text on 9/10 (2k to 23k chars) with `published_date` |
| `tinyfish.web.search` (web, `after_date`) | 200 | 4.0 s | $0 | 10 | 1 to 2 days | snippets |
| `tavily.web.search.news` (basic) | **432** | 0.7 s | $0 | | | Treg's Tavily account is over Tavily's plan limit |
| `tavily.web.search` (advanced, raw) | **432** | 0.7 s | $0 | | | same |
| `perplexity.web.search` | 200 | 0.8 s | $0.005 | 10 | mixed, 2025-07 to 10-17 | 0.5k to 1.8k snippets; no date filter |
| `perplexity.web.answer.low` | 200 | 7.0 s | $0.00301 | answer | correct | "-$82.4M on 10-16; 10-17 was Saturday", 2 searches, cited |
| `keenable.web.search` (`realtime`) | 200 | 0.8 s | $0.004 | 10 | 10-16 to 10-17 | 0.5k to 5.8k snippets with `published_at` |
| `exa.web.search` (`category=news`) | 200 | 0.8 s | $0.007 | 10 | 10-16 to 10-18 | titles and dates (contents not requested) |
| `treg.web.search` (routed, served by crawl4ai) | 200 | 1.4 s | $0.00015 | 11 | undated | evergreen flow-tracker pages; not news |
| `anyapi.x.search.posts` (`Top`) | 200 | 2.9 s | $0.0006 | 20 | 10-11 to 10-15 | 19/20 verified authors; Top ranking surfaces promotions |
| `crawl4ai.youtube.video.captions` | 200 | 11.7 s | $0.00165 | 1 | | transcript text and timed segments, language list |

Treg's routed news plan listed Tavily as not exhausted, but the call failed with 432. A routed
tool would have skipped it. A direct call to the Tavily id simply fails without a charge.

Treg's own measured statistics, from the `access` plans:

| Routed tool | Rung | Price | Hit rate | OK rate | p50 |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `treg.web.search.news` | 1 tinyfish | $0 | 0.81 | 0.998 | 1.3 s |
| | 2 search1api | $0.001 | 0.84 | 0.991 | 2.2 s |
| | 3 exa | $0.007 | 0.99 | 1.000 | 0.8 s |
| | 4 tavily | $0.008 | 0.99 | 1.000 | 1.4 s |
| `treg.x.search.posts` | 1 anyapi | $0.00075 | 0.69 | 1.000 | 1.6 s |
| | 2 tikhub | $0.001 | 0.86 | 1.000 | 2.4 s |
| | 3 justoneapi | $0.0148 | 0.31 | 0.999 | 3.0 s |

## How it maps onto what we use

| Our need today | Today | Best on Treg | Price per call |
| :--- | :--- | :--- | ---: |
| News with full text (macro, regulatory, technical) | Tavily advanced news, `include_raw_content` | TinyFish news with `fetch={}` | $0 |
| News fallback | Claude web search, $0.035 | Keenable `realtime` (long snippets, dated), then Exa news | $0.004 / $0.007 |
| Market analysis (ETF flows, on-chain) | Perplexity agent `low`, own key | Same endpoint through Treg | $0.003 measured |
| Geopolitical | Perplexity agent `fast`, then Tavily | Perplexity `fast` through Treg, then TinyFish news | ≤$0.01 / $0 |
| Social pulse | Tavily on social domains, then Perplexity social | X search through AnyAPI with `Latest`, `since:` and `min_faves:`, then TikHub; Reddit through `anyapi.reddit.search` (not tested) | $0.00075 / $0.001 |
| YouTube transcripts | BrightData YouTube (not in the daily run) | crawl4ai captions, then ScrapeCreators | $0.00165 / $0.00188 |
| Page fetch | BrightData Web Unlocker (not in the daily run) | TinyFish fetch (10 URLs per call), then Keenable fetch | $0 / $0.004 |
| Persona search tool (crowd chain, live runs) | Tavily | TinyFish web or news search | $0 |

The X API itself costs $200 a month. Treg reaches the same posts through third-party
scrapers for under a tenth of a cent per call. Those scrapers are not X's official API,
which is a terms-of-service grey area for X data. The official `x.x.*` endpoints on Treg need
an OAuth connection and cost $0.005 per post.

## Recommendation

1. **Make TinyFish the first rung for every news section.** It is free, fresh, and with
   `fetch={}` it returns the full article text that Tavily's raw content gives us now.
   We already hold `TINYFISH_API_KEY`. Registered in Treg, it is unmetered, and the same key
   also works directly against TinyFish if Treg is down.
2. **Use Keenable, then Exa, as the paid news fallback.** Both returned ten dated articles
   from the last two days in under a second, at $0.004 and $0.007.
3. **Keep Perplexity for market analysis and geopolitical.** It was the only source that
   answered the ETF-flow question with the right number. Through Treg it costs the same.
4. **Move social pulse to real X search.** Use AnyAPI first and TikHub second, with
   `queryType=Latest`, a `since:` date and a `min_faves:` floor, because `Top` over a week
   surfaced giveaways and promotions.
5. **Use our own Tavily key through Treg.** Treg's shared Tavily pool is exhausted, but
   with our key connected the newspaper's exact Tavily call works (see below).
6. **Keep Claude web search as the last rung only.** Treg is early access with no SLA, so it
   must not be the only path. The Claude rung has not fired since 2026-09-21.

A full paper on this plan costs about one cent a day on Treg: four free TinyFish calls, two
Perplexity answers and two X searches. The $10.98 left lasts for years at that rate. Even at three cents a
day, with paid fallbacks firing often, it lasts about a year.

## Our own keys in Treg (same day, second probe)

The owner registered our Tavily, Perplexity, BrightData and OpenRouter keys as Treg
connections. Treg's `access` route then reports `tier: tool, metered: false` for the Tavily
and Perplexity endpoints. Seven calls charged $0.001 in total, and that charge was the one
call that was forced onto Treg's own key.

| Call | HTTP | Latency | Treg charge | Served by | Result |
| :--- | :---: | ---: | ---: | :--- | :--- |
| `tavily.web.search.news` (basic) | 200 | 1.6 s | $0 | our Tavily key | 10 results, 1 Tavily credit |
| `tavily.web.search` (advanced, `include_raw_content=markdown`, the newspaper's call) | 200 | 2.8 s | $0 | our Tavily key | 5 articles from 10-18, raw text 5k to 57k chars, 2 credits |
| `perplexity.web.search` | 200 | 0.6 s | $0 | our Perplexity key | 10 results |
| `perplexity.web.answer.low` | 200 | 4.2 s | $0 | our Perplexity key | correct (-$82.4M on 10-16); $0.00162 billed by Perplexity |
| `brightdata/request` (Web Unlocker, our zone, markdown) | 200 | 2.4 s | $0 | our BrightData key | coindesk.com/markets, 22k chars |
| `treg.web.search.news` (routed) | 200 | 0.6 s | $0 | our Tavily key | own key chosen before free TinyFish |
| same, `X-Treg-Route-Exclude: tavily,tinyfish` | 200 | 2.1 s | $0.001 | search1api on Treg's key | 2 results |

BrightData has no catalog id for the Web Unlocker. It is called in the named-tool form
`/call/brightdata/<path>`, and Treg injects our token. The zone still goes in the body.

### Which key Treg uses, and what happens when one fails

Treg's usage guide gives a fixed credential ladder per call:

1. a tool the team registered for that provider (our connection);
2. a stored secret for that provider;
3. only then Treg's own key, charged to the balance.

- **Our key always wins.** Treg does not fall back from our key to its own key. A call on
  our key that fails is relayed back unchanged.
- **Direct endpoint ids never switch provider.** "treg does not switch providers on your
  behalf". When Treg's own pool is empty it answers 503 with an `alternatives` list.
- **Routed tools (`treg.*`) do fall back.** On a provider error they try the next candidate,
  at most two more, and on a miss they keep going cheapest first, within
  `X-Treg-Route-Max-Cost` (default $1). A vendor 4xx counts as the caller's fault and stops
  the route. An own-key quota error such as Tavily's 432 is a 4xx, so it would likely stop
  the route. This last point is from the guide and was not tested.
- **Own keys go first in routing.** "your own keys first, then the cheapest expected cost
  per hit". With our Tavily key connected, the routed news tool spends Tavily credits
  before trying free TinyFish. `X-Treg-Route-Prefer: tinyfish` or a direct TinyFish call
  keeps the free rung first.

So the fallback chain should live in our code: call each endpoint id directly, and move to
the next rung on a non-200, a 402/503, or an empty or undated result. The routed tools are
a convenience, not the safety net.

## Rate limits, and how a failed call reaches a good answer

TinyFish is now also a registered connection (the owner's own key), so its calls are
unmetered too. Its published limits (tinyfish.ai/pricing, 2026-10-18):

| TinyFish product | Price | Limit |
| :--- | ---: | :--- |
| Search and news search (one shared limit) | $0 | 30 a minute, 500 an hour |
| Fetch | $0 | 150 URLs a minute, 1,000 URLs a day |

A search with `fetch={}` probably also draws on the fetch limit, at about ten URLs a
search. A day needs about 5 newspaper searches and at most 25 persona searches
(`CROWD_SEARCH_CAP_PER_DAY`). The risk is a burst: when the crowd runs, those 25 searches
can land inside one minute.

Treg does not switch provider for us, so `TregService` handles all three failure modes itself:

1. **Before the limit.** A shared sliding-window limiter per provider bucket
   (`PROVIDER_LIMITS`) holds the 31st TinyFish search until a slot frees. If the wait would
   be longer than `max_wait_s` (20 s by default), the call is not sent. It returns 429
   `local_rate_limit` at once.
2. **At the provider.** A provider 429 is retried once, after its `retry_after_s` or 2 s,
   capped at 5 s.
3. **After that.** `first_usable(rungs, start, end, min_items=3)` runs the rungs in order.
   It stops at the first answer that returned 2xx with at least three results dated inside
   the window. Any non-2xx, an exception, or too few dated results moves it to the next
   rung. Every attempt is recorded with its reason and cost. When nothing qualifies, it
   returns the answer with the most dated results and `served_by=None`, so the caller can
   go to its own last resort, the Claude web search.

The limiter is per process. The daily run is one process, so this covers it. The fetch
limit of 1,000 URLs a day is not tracked across processes. 18 free-tier unit tests cover
dates, request shapes, normalisers, the limiter, the retry and the ladder.

## Stage 0: ten stored days through Treg (2026-10-08 to 10-17)

`scripts/treg_source_trial.py` reran each day's stored section queries against the
section's window: two days back, seven for regulatory. Each news section ran on TinyFish,
Keenable and Exa. The three sections Tavily serves today were also rerun on Tavily with our
key, so every provider ran under the same conditions: queried today, for a past window.
Social pulse was run as an X search (TikHub and AnyAPI, ranked Top) instead.

The trial made 200 calls, read the database once and wrote nothing. Treg spend was $0.566,
which matched the estimate. Tavily used about 60 of our credits. No call failed and no rate
limit was hit.

**TinyFish needs short queries.** The stored queries are lists of about 25 keywords, and
TinyFish answers 200 with zero results for every one, with or without a date filter. With
the date words removed and the query cut to its first seven words, it returns results. The
trial used that short form for TinyFish only.

**How to read the coverage column.** It is the share of the stored digest's numbers that
appear in the answer. The digest was written from the stored Tavily or Perplexity page, so
the measure favours the provider that served that day. Treat the Tavily rerun as the
ceiling for a later rerun, not 1.0.

| Section | Provider | Results | Dated in window | With article text | Coverage | p50 | Cost, 10 days |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| macro | TinyFish (short query) | 7.6 | 4.0 | 6.3 | 0.59 | 13.0 s | $0 |
| | Keenable | 10.0 | 6.5 | 9.6 | **0.63** | 2.5 s | $0.04 |
| | Exa | 10.0 | 8.8 | 8.0 | 0.48 | 2.3 s | $0.07 |
| | Tavily rerun | 7.0 | 3.7 | 5.0 | 0.53 | 10.7 s | credits |
| regulatory | TinyFish (short query) | 2.6 | 2.1 | 2.0 | 0.17 | 5.6 s | $0 |
| | Keenable | 10.0 | 7.4 | 8.2 | 0.31 | 1.4 s | $0.04 |
| | Exa | 10.0 | 9.6 | 7.1 | 0.17 | 1.8 s | $0.07 |
| | Tavily rerun | 7.8 | 5.8 | 6.5 | **0.81** | 7.9 s | credits |
| technical | TinyFish (short query) | 5.5 | 2.7 | 4.4 | 0.33 | 4.8 s | $0 |
| | Keenable | 10.0 | 7.3 | 9.4 | 0.34 | 1.1 s | $0.04 |
| | Exa | 10.0 | 9.2 | 8.5 | 0.31 | 1.4 s | $0.07 |
| | Tavily rerun | 5.8 | 4.2 | 5.3 | **0.39** | 7.2 s | credits |
| geopolitical (stored: Perplexity) | TinyFish (short query) | 4.4 | 1.6 | 3.3 | 0.11 | 5.2 s | $0 |
| | Keenable | 10.0 | 7.4 | 9.3 | **0.42** | 1.2 s | $0.04 |
| | Exa | 10.0 | 9.5 | 7.7 | 0.39 | 1.4 s | $0.07 |
| market (stored: Perplexity) | TinyFish (short query) | 7.6 | 4.2 | 7.1 | 0.33 | 4.7 s | $0 |
| | Keenable | 10.0 | 4.7 | 8.7 | 0.40 | 1.3 s | $0.04 |
| | Exa | 10.0 | 9.6 | 7.7 | **0.47** | 1.3 s | $0.07 |
| social (stored: Tavily social) | X via TikHub | 19.6 | 14.9 | | 0.14 | 3.8 s | $0.01 |
| | X via AnyAPI | 19.8 | 14.6 | | 0.14 | 3.2 s | $0.006 |

The same ten days, run as the ladder TinyFish, then Keenable, then Exa. A rung needs three
dated results to be used:

| Section | Served by TinyFish / Keenable / Exa | Coverage | Tavily rerun | Cost, 10 days |
| :--- | :--- | ---: | ---: | ---: |
| macro | 6 / 4 / 0 | 0.62 | 0.53 | $0.016 |
| regulatory | 2 / 8 / 0 | 0.31 | 0.81 | $0.032 |
| technical | 6 / 4 / 0 | 0.42 | 0.39 | $0.016 |
| geopolitical | 2 / 8 / 0 | 0.44 | | $0.032 |
| market | 8 / 2 / 0 | 0.39 | | $0.008 |

Every section got a usable answer on every day, and the whole ladder cost about one cent a
day. On macro and technical it matched or beat a Tavily rerun. On regulatory it did not,
because Tavily's week window with full text is clearly better there. Social coverage is low
by construction: the stored digest came from web pages, and X is a different signal. It
needs its own digest trial before it can replace anything.

### Chains per section (stage 2 proposal)

| Section | Rungs, in order |
| :--- | :--- |
| macro, technical | TinyFish (short query) → Keenable → Exa → Tavily (our key) → Claude web search |
| regulatory | Tavily (our key, week) → Keenable → Exa → Claude web search |
| geopolitical | Perplexity `fast` → Keenable → Exa (replaces the Tavily fallback) |
| market | Perplexity `low` → Exa → Keenable → Claude web search |
| social | Tavily social as today, with X (TikHub, then AnyAPI) added as a second page after a digest trial |
| persona `web_search` | TinyFish news → Keenable (the persona queries are already short) |

Stage 2 also needs the query prompt to emit a short TinyFish query beside the long one,
and the persona date filter to read `TregItem.published_at`. Today that filter reads
`published_date` and drops undated items.

## Stage 2: the newspaper ladders (done 2026-10-18)

The owner chose Tavily first, because it costs credits we already have. The plan has 1,000
credits a month, and the paper uses about 240 of them; personas searched 0 or 1 times a day
since 10-04. TinyFish comes next, with short queries, then Keenable, then Exa.

| Section | Ladder as built |
| :--- | :--- |
| macro_economic | Tavily advanced → TinyFish → Keenable → Exa → Claude web search |
| regulatory_political | Tavily week → TinyFish → Keenable → Exa → Claude web search |
| technical_trading | Tavily day → TinyFish → Keenable → Exa → Claude web search |
| market_analysis | Perplexity `low` → Tavily day → TinyFish → Keenable → Exa → Claude web search |
| geopolitical_global | Perplexity `fast` → Tavily day → TinyFish → Keenable → Exa |
| social_pulse | unchanged: Tavily social → Perplexity social |

- **Short queries.** The existing Haiku 5.5 query call now also returns
  `tinyfish_queries`: two to four short queries without a date, per news section. They
  are stored in `daily_newspapers.queries`. If the model leaves a section out,
  `NewspaperQueries.short_queries()` splits the long query into six-word pieces with the
  date words removed. The date goes to TinyFish as `after_date`/`before_date`.
- **TinyFish rung.** Every short query runs in parallel. Articles are merged by URL, kept
  only when dated inside the window (two days, a week for regulatory), newest first, at
  most 10, each cut to 6,000 characters. The rung needs three articles.
- **Record.** `SourceResult.source_name` is the rung that served the section, and
  `rungs_tried` lists the rungs it fell through. The content keeps the
  `[primary X unusable: ...]` prefix, followed by `[fallback Y unusable: ...]` lines.
- **Tests.** 13 free-tier tests cover the ladder order, the window filter, deduplication,
  the split fallback, cost recording, the prompt examples and the schema cleaning.
  The full free suite passes: 450 tests.

**Live check on 2026-10-17, writing nothing.** The real Haiku call returned short queries
for all five sections. With Tavily and Perplexity forced to fail, TinyFish served every
section with 10 dated articles, between 24k and 39k characters, for $0. With real Tavily,
the technical section stopped at Tavily.

**Known limit: the queries are a fixed template.** The query call receives only the asset
and the date. Its long queries, and now its short ones, are close copies of the first BTC
example on every day: 15 of 15 short queries matched it on two BTC dates, and 6 of 15 for
ETH. This is not new; the stored long queries look the same. Freshness comes from the
date filters. Giving the query call the previous day's digest headlines would let it ask
about what is new. That would be a separate change to the query prompt.

**Output schema block: no effect, so not added.** Five real Haiku 5.5 calls per variant ran
on BTC 10-17, BTC 10-12, ETH, SOL and PAXG. The variants were the prompt as built, and the
same prompt plus an explicit output JSON schema. They scored the same on every measure:

| Measure | As built | Plus schema |
| :--- | ---: | ---: |
| Strict JSON with keys in order | 5/5 | 5/5 |
| Sections with 2 to 4 short queries | 25/25 | 25/25 |
| Short queries outside 2 to 6 words, or with a date | 0 | 0 |
| Short-query words found in the section's long query | 0.95 | 0.95 |
| Copied from the examples | 53/75 | 53/75 |

## Open questions before code

- **Cache:** do archive-cache answers come from other teams' identical queries? Send `Cache-Control: no-cache` on every live newspaper call either way, as these probes did.
- **TinyFish dates:** search results carry relative dates. `fetch` adds `published_date`, so the agent should read that field, not the relative label.
- **Refunds:** the terms state no refund or expiry policy for the prepaid balance. Ask support before topping up more.

## Next step

Add a `TregService` in `infra/services/` (async httpx, `X-Treg-Token`, cost header logged
into the LangSmith span). Then rerun the ten stored newspaper days (2026-10-08 to 10-17)
through TinyFish, Keenable and AnyAPI beside the stored Tavily and Perplexity pages, writing
nothing. Compare section coverage, dated items and how many digest numbers can be found in
the sources, in the same way as the Claude trial in `2026-10-18-openai-to-claude.md`.
