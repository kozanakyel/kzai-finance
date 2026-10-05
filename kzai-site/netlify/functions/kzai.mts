import type { Config, Context } from '@netlify/functions'

/**
 * Read-only proxy to the KZAI API. The browser calls same-origin `/api/...`;
 * this function adds the bearer key server-side, so the key never reaches
 * the client bundle. Only the nine endpoints the site reads are allowed
 * through — anything else is a 404, so the function can never become an
 * open relay. Request headers are never logged.
 */

const ALLOWED: RegExp[] = [
  /^\/health$/,
  /^\/crowd\/latest$/,
  /^\/crowd\/days\/\d{4}-\d{2}-\d{2}$/,
  /^\/crowd\/record$/,
  /^\/crowd\/people$/,
  /^\/crowd\/messages\/\d{4}-\d{2}-\d{2}$/,
  /^\/crowd\/beliefs$/,
  /^\/crowd\/tool-calls\/\d{4}-\d{2}-\d{2}$/,
  /^\/newspaper\/\d{4}-\d{2}-\d{2}$/,
]

// `population` selects btc-v1 / btc-v2 (the server picks the newest with
// runs when it is absent); `start` / `end` bound /crowd/beliefs.
const ALLOWED_QUERY = new Set(['symbol', 'population', 'start', 'end'])

function json(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
  })
}

export default async (req: Request, _context: Context): Promise<Response> => {
  if (req.method !== 'GET') {
    return json({ detail: 'read-only: GET only' }, 405)
  }

  const url = new URL(req.url)
  const path = url.pathname.replace(/^\/api/, '') || '/'
  if (!ALLOWED.some((re) => re.test(path))) {
    return json({ detail: `no such endpoint: ${path}` }, 404)
  }

  const key = Netlify.env.get('KZAI_API_KEY')
  if (!key) {
    return json({ detail: 'the site is missing its API key (KZAI_API_KEY)' }, 503)
  }
  const base = (Netlify.env.get('KZAI_API_BASE') ?? 'https://api.kzai.org').replace(/\/$/, '')

  const upstream = new URL(base + path)
  for (const [k, v] of url.searchParams) {
    if (ALLOWED_QUERY.has(k)) upstream.searchParams.set(k, v)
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
  const headers = new Headers({
    'Content-Type': res.headers.get('content-type') ?? 'application/json',
  })
  if (res.ok) {
    // The data changes once a day; one upstream call per five minutes per
    // path serves every visitor from the CDN.
    headers.set('Cache-Control', 'public, max-age=60')
    headers.set('Netlify-CDN-Cache-Control', 'public, s-maxage=300, stale-while-revalidate=600')
  } else {
    headers.set('Cache-Control', 'no-store')
  }
  // Upstream status and body pass through verbatim so a 404's `detail`
  // reaches the page.
  return new Response(body, { status: res.status, headers })
}

export const config: Config = {
  path: '/api/*',
}
