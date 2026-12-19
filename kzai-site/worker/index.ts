/**
 * Cloudflare Worker for kzai.org.
 *
 * Static assets (the Vite build in ./dist) are served by Cloudflare directly
 * and cost nothing; this script only runs for `/api/*` (see `run_worker_first`
 * in wrangler.jsonc). Everything else, including SPA routes, falls through to
 * the asset binding with single-page-application fallback.
 *
 * `/api/*` is a read-only proxy to the record API: the browser calls
 * same-origin `/api/...`, this script adds the bearer key server-side, so the
 * key never reaches the client bundle. Only the paths the pages read are
 * allowed through — anything else is a 404, so the Worker can never become an
 * open relay. Rows about one person are cut down to the fields the pages draw
 * (see PERSON_ROWS). Cache misses are rate limited per visitor, so nobody can run the
 * API or its database from here. Request headers are never logged.
 *
 * KZAI_API_KEY is a secret (`wrangler secret put KZAI_API_KEY` or the
 * dashboard); KZAI_API_BASE is a plain var in wrangler.jsonc.
 */

type Env = {
  ASSETS: { fetch(request: Request): Promise<Response> }
  KZAI_API_KEY?: string
  KZAI_API_BASE?: string
  API_LIMITER?: { limit(options: { key: string }): Promise<{ success: boolean }> }
}

type Ctx = { waitUntil(promise: Promise<unknown>): void }

// The public site shows its three arenas (Bitcoin, Ethereum, Starknet), and only what its
// pages read. Other coins and the rest of the API exist behind the API key.
const ALLOWED: RegExp[] = [
  /^\/crowd\/latest\/(?:BTCUSDT|ETHUSDT|STRKUSDT)$/,
  /^\/crowd\/days\/(?:BTCUSDT|ETHUSDT|STRKUSDT)\/\d{4}-\d{2}-\d{2}$/,
  /^\/crowd\/record\/(?:BTCUSDT|ETHUSDT|STRKUSDT)$/,
  /^\/crowd\/scorecard\/(?:BTCUSDT|ETHUSDT|STRKUSDT)$/,
  /^\/crowd\/people\/(?:BTCUSDT|ETHUSDT|STRKUSDT)$/,
  /^\/crowd\/tool-calls\/(?:BTCUSDT|ETHUSDT|STRKUSDT)\/\d{4}-\d{2}-\d{2}$/,
  /^\/newspaper\/(?:BTCUSDT|ETHUSDT|STRKUSDT)\/\d{4}-\d{2}-\d{2}$/,
  /^\/anchors\/(?:BTCUSDT|ETHUSDT|STRKUSDT)$/,
  /^\/anchors\/(?:BTCUSDT|ETHUSDT|STRKUSDT)\/\d{4}-\d{2}-\d{2}\/proof$/,
]

// A day's OpenTimestamps proof is a small binary file: it passes through byte for
// byte and downloads under a readable name.
const PROOF = /^\/anchors\/(BTC|ETH|STRK)USDT\/(\d{4}-\d{2}-\d{2})\/proof$/

// The crowds a page can pin (the server picks the newest with runs when none
// is asked for). No other query reaches the API or the cache key.
const POPULATIONS = new Set(['crowd-v1', 'crowd-v2', 'crowd-v3'])

// A day before the project began or after tomorrow cannot exist.
const FIRST_DAY_MS = Date.UTC(2026, 0, 1)
const ONE_DAY_MS = 86_400_000

// The data changes once a day; one upstream call per five minutes per path
// serves every visitor from Cloudflare's cache.
const EDGE_TTL_SECONDS = 300
const BROWSER_TTL_SECONDS = 60
// A missing row stays missing for a while: repeats never reach the API.
const MISS_TTL_SECONDS = 60

// What a visitor may read about one person. The API answers the site's key with
// every field it has (beliefs, life summary, journal, model, starting wallet);
// the pages draw far less. A person row keeps only the fields named here, so a
// field added to the API later stays private until a page needs it.
// `true` keeps a value whole; an object keeps only its named keys, and applies
// to every item when the value is a list.
type Shape = true | { [key: string]: Shape }

const PERSON: Shape = {
  code: true, archetype: true, subtype: true, round: true, follows: true, groups: true,
  loss_tolerance_pct: true, patience_days: true, leverage: true, reads: true,
  as_of: true, units: true, equity_usd: true, pnl_pct: true, mood: true, last_actions: true,
}

const PERSON_DAY: Shape = {
  code: true, archetype: true, subtype: true, action: true, trigger: true, order_source: true,
  deposit_usd: true, round: true, asleep: true,
  prompt_version: true, read: true, read_note: true, conviction: true,
  evidence: { source: true, quote: true, value: true }, grounding_ok: true, n_tool_calls: true,
  standing_orders: { kind: true, pct: true, sell_pct: true }, order_usd: true,
  requested_pct: true, executed_pct: true, capped: true, confidence: true, equity_usd: true,
  pnl_pct: true, realized_pnl_usd: true, drawdown_pct: true, mood: true, fallback: true,
  fallback_reason: true, journal: true, cost_usd: true, latency_s: true,
}

const TOOL_CALL: Shape = {
  code: true, tool: true, arguments: { query: true }, ok: true, n_results: true,
  n_dropped_after_close: true,
}

// Which list of person rows each path carries, and the shape its rows keep.
const PERSON_ROWS: { path: RegExp; key: string; shape: Shape }[] = [
  { path: /^\/crowd\/people\//, key: 'people', shape: PERSON },
  { path: /^\/crowd\/days\//, key: 'people', shape: PERSON_DAY },
  { path: /^\/crowd\/tool-calls\//, key: 'tool_calls', shape: TOOL_CALL },
]

function pick(value: unknown, shape: Shape): unknown {
  if (shape === true || value === null || typeof value !== 'object') return value
  if (Array.isArray(value)) return value.map((item) => pick(item, shape))
  const source = value as Record<string, unknown>
  const kept: Record<string, unknown> = {}
  for (const key of Object.keys(shape)) {
    if (key in source) kept[key] = pick(source[key], shape[key])
  }
  return kept
}

/** The body a visitor gets: person rows cut down to what the pages draw. */
function publicBody(path: string, body: string): string {
  const rule = PERSON_ROWS.find((r) => r.path.test(path))
  if (!rule) return body
  let data: unknown
  try {
    data = JSON.parse(body)
  } catch {
    return body
  }
  if (data === null || typeof data !== 'object' || Array.isArray(data)) return body
  const whole = data as Record<string, unknown>
  if (!(rule.key in whole)) return body
  return JSON.stringify({ ...whole, [rule.key]: pick(whole[rule.key], rule.shape) })
}

function json(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' },
  })
}

function possibleDay(path: string): boolean {
  const day = path.match(/\d{4}-\d{2}-\d{2}(?=(\/proof)?$)/)
  if (!day) return true
  const ms = Date.parse(`${day[0]}T00:00:00Z`)
  return ms >= FIRST_DAY_MS && ms <= Date.now() + ONE_DAY_MS
}

/** A limiter that fails must never take the site down with it. */
async function withinLimit(req: Request, env: Env): Promise<boolean> {
  if (!env.API_LIMITER) return true
  try {
    const key = req.headers.get('cf-connecting-ip') ?? 'unknown'
    const { success } = await env.API_LIMITER.limit({ key })
    if (!success) console.warn('api limiter refused a visitor')
    return success
  } catch (err) {
    console.error('api limiter failed', err)
    return true
  }
}

async function proxy(req: Request, env: Env, ctx: Ctx): Promise<Response> {
  if (req.method !== 'GET') {
    return json({ detail: 'read-only: GET only' }, 405)
  }

  const url = new URL(req.url)
  const path = url.pathname.replace(/^\/api/, '') || '/'
  if (!ALLOWED.some((re) => re.test(path)) || !possibleDay(path)) {
    return json({ detail: 'not found' }, 404)
  }
  const population = url.searchParams.get('population')
  if (population !== null && !POPULATIONS.has(population)) {
    return json({ detail: 'not found' }, 404)
  }

  const key = env.KZAI_API_KEY
  if (!key) {
    return json({ detail: 'the site is missing its API key (KZAI_API_KEY)' }, 503)
  }
  const base = (env.KZAI_API_BASE ?? 'https://api.kzai.org').replace(/\/$/, '')

  const upstream = new URL(base + path)
  const cacheUrl = new URL(url.origin + '/api' + path)
  if (population !== null) {
    upstream.searchParams.set('population', population)
    cacheUrl.searchParams.set('population', population)
  }

  // The Cache API is a no-op on *.workers.dev and works on kzai.org.
  const cache = (caches as unknown as { default: Cache }).default
  const cacheKey = new Request(cacheUrl.toString(), { method: 'GET' })
  const hit = await cache.match(cacheKey)
  if (hit) {
    const headers = new Headers(hit.headers)
    headers.set('Cache-Control', hit.ok ? `public, max-age=${BROWSER_TTL_SECONDS}` : 'no-store')
    headers.set('X-Content-Type-Options', 'nosniff')
    return new Response(hit.body, { status: hit.status, headers })
  }

  if (!(await withinLimit(req, env))) {
    return json({ detail: 'too many requests, try again in a minute' }, 429)
  }

  let res: Response
  try {
    res = await fetch(upstream, {
      headers: { Authorization: `Bearer ${key}`, Accept: 'application/json' },
      signal: AbortSignal.timeout(15_000),
    })
  } catch (err) {
    const reason = err instanceof Error ? err.message : 'unknown error'
    return json({ detail: `the record API did not answer (${reason})` }, 502)
  }

  const proofMatch = res.ok ? path.match(PROOF) : null
  const proofDay = proofMatch?.[2]
  if (proofMatch && proofDay) {
    const bytes = await res.arrayBuffer()
    const name = `kzai-${proofMatch[1].toLowerCase()}-${proofDay}${population === null ? '' : `-${population}`}.ots`
    const fileHeaders = { 'Content-Type': 'application/octet-stream', 'Content-Disposition': `attachment; filename="${name}"` }
    ctx.waitUntil(
      cache.put(cacheKey, new Response(bytes.slice(0), { status: 200, headers: { ...fileHeaders, 'Cache-Control': `public, max-age=${EDGE_TTL_SECONDS}` } })),
    )
    return new Response(bytes, {
      status: 200,
      headers: { ...fileHeaders, 'Cache-Control': `public, max-age=${BROWSER_TTL_SECONDS}`, 'X-Content-Type-Options': 'nosniff' },
    })
  }

  const raw = await res.text()
  // Errors pass through as they are; a good answer is cut down before it is
  // cached or sent, so the full rows never leave this function.
  const body = res.ok ? publicBody(path, raw) : raw
  const contentType = res.headers.get('content-type') ?? 'application/json'

  // Upstream status and body pass through verbatim so a 404's `detail`
  // reaches the page.
  if (!res.ok) {
    if (res.status === 404) {
      ctx.waitUntil(
        cache.put(
          cacheKey,
          new Response(body, {
            status: 404,
            headers: { 'Content-Type': contentType, 'Cache-Control': `public, max-age=${MISS_TTL_SECONDS}` },
          }),
        ),
      )
    }
    return new Response(body, {
      status: res.status,
      headers: { 'Content-Type': contentType, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' },
    })
  }

  ctx.waitUntil(
    cache.put(
      cacheKey,
      new Response(body, {
        status: res.status,
        headers: { 'Content-Type': contentType, 'Cache-Control': `public, max-age=${EDGE_TTL_SECONDS}` },
      }),
    ),
  )
  return new Response(body, {
    status: res.status,
    headers: { 'Content-Type': contentType, 'Cache-Control': `public, max-age=${BROWSER_TTL_SECONDS}`, 'X-Content-Type-Options': 'nosniff' },
  })
}

export default {
  async fetch(req: Request, env: Env, ctx: Ctx): Promise<Response> {
    const { pathname } = new URL(req.url)
    if (pathname === '/api' || pathname.startsWith('/api/')) {
      return proxy(req, env, ctx)
    }
    return env.ASSETS.fetch(req)
  },
}
