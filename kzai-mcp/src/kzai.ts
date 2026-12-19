/**
 * KZAI's read-only API, reached with the Worker's own key (env.KZAI_API_KEY,
 * a secret). Only the three live arenas (Bitcoin, Ethereum, Starknet) and the
 * paths kzai.org itself reads are called. A raw answer never leaves this file: it is cut down to its public,
 * by-temperament view first, and only that view is cached and returned.
 */

export type Env = {
  KZAI_API_KEY?: string
  KZAI_API_BASE?: string
  MCP_LIMITER?: { limit(options: { key: string }): Promise<{ success: boolean }> }
}

/** The live arenas. The same people trade each coin from a separate wallet. Bitcoin is the default. */
export const COINS = {
  bitcoin: { symbol: 'BTCUSDT', name: 'Bitcoin', tick: 'BTC' },
  ethereum: { symbol: 'ETHUSDT', name: 'Ethereum', tick: 'ETH' },
  starknet: { symbol: 'STRKUSDT', name: 'Starknet', tick: 'STRK' },
} as const
export const COIN_IDS = ['bitcoin', 'ethereum', 'starknet'] as const
export type CoinId = (typeof COIN_IDS)[number]
export type Coin = (typeof COINS)[CoinId]
export const coinOf = (id?: CoinId): Coin => COINS[id ?? 'bitcoin']
export const CROWDS = ['crowd-v1', 'crowd-v2', 'crowd-v3'] as const
export type Crowd = (typeof CROWDS)[number]

// A past day never changes: its answer is kept for a week. Anything that moves
// with the newest run (latest, record, scorecard, people) is kept 10 minutes.
const VIEW_VERSION = 'v2'
const LONG_TTL_S = 7 * 86_400
const SHORT_TTL_S = 600
const FIRST_DAY_MS = Date.UTC(2026, 0, 1)
const DAY_MS = 86_400_000

export class KzaiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

/** A date that can hold a stored day: from 2026-01-01 to tomorrow (UTC). */
export function possibleDay(day: string): boolean {
  const ms = Date.parse(`${day}T00:00:00Z`)
  return Number.isFinite(ms) && ms >= FIRST_DAY_MS && ms <= Date.now() + DAY_MS
}

/** Days two or more days old are settled; the newest ones may still be written. */
function settled(day: string | undefined): boolean {
  if (!day) return false
  return Date.parse(`${day}T00:00:00Z`) < Date.now() - 2 * DAY_MS
}

type Ctx = { waitUntil(promise: Promise<unknown>): void }

/**
 * GET one path of the API and return its view. `path` is the API path
 * (e.g. /crowd/days/BTCUSDT/2026-11-14); `view` turns the raw JSON into what
 * may be shown. Views are cached under a synthetic key on this Worker's host.
 */
export async function getView<T>(
  env: Env,
  ctx: Ctx | undefined,
  path: string,
  opts: { crowd?: Crowd; day?: string; viewName: string },
  view: (raw: any) => T,
): Promise<T> {
  const base = (env.KZAI_API_BASE ?? 'https://api.kzai.org').replace(/\/$/, '')
  const upstream = new URL(base + path)
  if (opts.crowd) upstream.searchParams.set('population', opts.crowd)

  // Bump VIEW_VERSION when a view's shape changes, so no old shape is served from the cache.
  const cacheKey = new Request(`https://mcp.kzai.org/__view/${VIEW_VERSION}/${opts.viewName}${path}?population=${opts.crowd ?? ''}`)
  const cache = (globalThis as unknown as { caches?: { default?: Cache } }).caches?.default
  if (cache) {
    const hit = await cache.match(cacheKey)
    if (hit) {
      if (hit.status === 404) throw new KzaiError(await hit.text(), 404)
      return (await hit.json()) as T
    }
  }

  const key = env.KZAI_API_KEY
  if (!key) throw new KzaiError('The server is missing its KZAI API key; this is a server fault, try again later.', 503)

  let res: Response
  try {
    res = await fetch(upstream.toString(), {
      headers: { Authorization: `Bearer ${key}`, Accept: 'application/json' },
      signal: AbortSignal.timeout(20_000),
    })
  } catch (err) {
    const reason = err instanceof Error ? err.name : 'unknown error'
    throw new KzaiError(`KZAI's record API did not answer (${reason}). Try again in a minute.`, 502)
  }

  if (res.status === 404) {
    const message = 'not found'
    if (cache) {
      const put = cache.put(cacheKey, new Response(message, { status: 404, headers: { 'Cache-Control': `max-age=${SHORT_TTL_S}` } }))
      if (ctx) ctx.waitUntil(put)
      else await put
    }
    throw new KzaiError(message, 404)
  }
  if (!res.ok) {
    throw new KzaiError(`KZAI's record API answered HTTP ${res.status}. Try again later.`, 502)
  }

  const shaped = view(await res.json())
  if (cache) {
    const ttl = settled(opts.day) ? LONG_TTL_S : SHORT_TTL_S
    const put = cache.put(
      cacheKey,
      new Response(JSON.stringify(shaped), { headers: { 'Content-Type': 'application/json', 'Cache-Control': `max-age=${ttl}` } }),
    )
    if (ctx) ctx.waitUntil(put)
    else await put
  }
  return shaped
}

export const paths = {
  latest: (c: Coin) => `/crowd/latest/${c.symbol}`,
  day: (c: Coin, d: string) => `/crowd/days/${c.symbol}/${d}`,
  newspaper: (c: Coin, d: string) => `/newspaper/${c.symbol}/${d}`,
  record: (c: Coin) => `/crowd/record/${c.symbol}`,
  scorecard: (c: Coin) => `/crowd/scorecard/${c.symbol}`,
  people: (c: Coin) => `/crowd/people/${c.symbol}`,
}
