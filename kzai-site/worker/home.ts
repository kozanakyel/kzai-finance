import { COINS, coinOf } from '../src/lib/coins.ts'
import { checked, stripText, summarize, type Snapshots } from '../src/lib/homeStats.ts'

export type HomeEnv = {
  HOME_STATS?: { get(key: string): Promise<string | null>; put(key: string, value: string): Promise<void> }
  KZAI_API_KEY?: string
  KZAI_API_BASE?: string
}

const key = 'home-stats-v1'

async function read(env: HomeEnv): Promise<Snapshots> {
  const raw = await env.HOME_STATS?.get(key)
  const stored = raw && JSON.parse(raw)
  const result: Snapshots = {}
  for (const { symbol } of COINS) {
    const value = checked(stored?.[symbol])
    if (value) result[symbol] = value
  }
  return result
}

// One scheduled writer, never a visitor-triggered request to the origin.
export async function refresh(env: HomeEnv) {
  if (!env.HOME_STATS || !env.KZAI_API_KEY) throw new Error('Home stats bindings missing')
  const data = await read(env)
  const before = JSON.stringify(data)
  const base = (env.KZAI_API_BASE ?? 'https://api.kzai.org').replace(/\/$/, '')
  async function get(path: string) {
    const response = await fetch(base + '/crowd/' + path, {
      headers: { Authorization: 'Bearer ' + env.KZAI_API_KEY, Accept: 'application/json' },
      signal: AbortSignal.timeout(15000), redirect: 'manual',
    })
    if (!response.ok) throw new Error('Record unavailable')
    return response.json()
  }
  const results = await Promise.allSettled(COINS.map(async ({ symbol }) => {
    const [latest, record] = await Promise.all([get('latest/' + symbol), get('record/' + symbol)])
    const next = summarize(symbol, latest, record)
    if (!next || next.date < (data[symbol]?.date ?? '')) throw new Error('Inconsistent record')
    data[symbol] = next
  }))
  const after = JSON.stringify(data)
  if (before !== after) await env.HOME_STATS.put(key, after)
  if (results.some(r => r.status === 'rejected')) throw new Error('Incomplete home stats refresh')
}

export async function homepage(request: Request, env: HomeEnv & {
  ASSETS: { fetch(request: Request): Promise<Response> }
}) {
  const url = new URL(request.url)
  const coin = coinOf(url.searchParams.get('coin'))
  const [template, data] = await Promise.all([
    env.ASSETS.fetch(new Request(new URL('/home-' + coin.id + '.txt', url))),
    read(env).catch((): Snapshots => ({})),
  ])
  if (!template.ok) return new Response('Home unavailable', { status: 503 })
  const headers = new Headers(template.headers)
  for (const name of ['Content-Length', 'Content-Encoding', 'ETag', 'Last-Modified', 'Content-Range']) headers.delete(name)
  headers.set('Content-Type', 'text/html; charset=utf-8')
  headers.set('Cache-Control', 'private, no-store')
  const text = stripText(data[coin.symbol])
  const stats = encodeURIComponent(JSON.stringify(data))
  const html = (await template.text())
    .replace('id="root"', `id="root" data-arena="${coin.id}" data-stats="${stats}"`)
    .replace(/(<span data-stat="(date|trades|days|returns)"[^>]*>)[^<]*/g,
      (_, tag, slot: keyof typeof text) => tag + text[slot])
  return new Response(request.method === 'HEAD' ? null : html, { headers })
}
