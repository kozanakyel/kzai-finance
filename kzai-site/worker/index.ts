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
 * key never reaches the client bundle. Only the nine
 * endpoints the site reads are allowed through — anything else is a 404, so
 * the Worker can never become an open relay. Request headers are never logged.
 *
 * KZAI_API_KEY is a secret (`wrangler secret put KZAI_API_KEY` or the
 * dashboard); KZAI_API_BASE is a plain var in wrangler.jsonc.
 */

type Env = {
  ASSETS: { fetch(request: Request): Promise<Response> }
  KZAI_API_KEY?: string
  KZAI_API_BASE?: string
}

type Ctx = { waitUntil(promise: Promise<unknown>): void }

// The public site shows Bitcoin only. Other coins exist behind the API key.
const ALLOWED: RegExp[] = [
  /^\/health$/,
  /^\/crowd\/latest\/BTCUSDT$/,
  /^\/crowd\/days\/BTCUSDT\/\d{4}-\d{2}-\d{2}$/,
  /^\/crowd\/record\/BTCUSDT$/,
  /^\/crowd\/people\/BTCUSDT$/,
  /^\/crowd\/messages\/BTCUSDT\/\d{4}-\d{2}-\d{2}$/,
  /^\/crowd\/beliefs\/BTCUSDT$/,
  /^\/crowd\/tool-calls\/BTCUSDT\/\d{4}-\d{2}-\d{2}$/,
  /^\/newspaper\/BTCUSDT\/\d{4}-\d{2}-\d{2}$/,
]

// `population` selects crowd-v1 / crowd-v2 (the server picks the newest with
// runs when it is absent); `start` / `end` bound /crowd/beliefs.
const ALLOWED_QUERY = new Set(['population', 'start', 'end'])

// The data changes once a day; one upstream call per five minutes per path
// serves every visitor from Cloudflare's cache.
const EDGE_TTL_SECONDS = 300
const BROWSER_TTL_SECONDS = 60

function json(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
  })
}

async function proxy(req: Request, env: Env, ctx: Ctx): Promise<Response> {
  if (req.method !== 'GET') {
    return json({ detail: 'read-only: GET only' }, 405)
  }

  const url = new URL(req.url)
  const path = url.pathname.replace(/^\/api/, '') || '/'
  if (!ALLOWED.some((re) => re.test(path))) {
    return json({ detail: `no such endpoint: ${path}` }, 404)
  }

  const key = env.KZAI_API_KEY
  if (!key) {
    return json({ detail: 'the site is missing its API key (KZAI_API_KEY)' }, 503)
  }
  const base = (env.KZAI_API_BASE ?? 'https://api.kzai.org').replace(/\/$/, '')

  // Only allow-listed query parameters reach the API or the cache key.
  const upstream = new URL(base + path)
  const cacheUrl = new URL(url.origin + '/api' + path)
  for (const [k, v] of url.searchParams) {
    if (ALLOWED_QUERY.has(k)) {
      upstream.searchParams.set(k, v)
      cacheUrl.searchParams.set(k, v)
    }
  }

  // The Cache API is a no-op on *.workers.dev and works on kzai.org.
  const cache = (caches as unknown as { default: Cache }).default
  const cacheKey = new Request(cacheUrl.toString(), { method: 'GET' })
  const hit = await cache.match(cacheKey)
  if (hit) {
    const headers = new Headers(hit.headers)
    headers.set('Cache-Control', `public, max-age=${BROWSER_TTL_SECONDS}`)
    return new Response(hit.body, { status: hit.status, headers })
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

  const body = await res.text()
  const contentType = res.headers.get('content-type') ?? 'application/json'

  // Upstream status and body pass through verbatim so a 404's `detail`
  // reaches the page.
  if (!res.ok) {
    return new Response(body, {
      status: res.status,
      headers: { 'Content-Type': contentType, 'Cache-Control': 'no-store' },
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
    headers: { 'Content-Type': contentType, 'Cache-Control': `public, max-age=${BROWSER_TTL_SECONDS}` },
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
