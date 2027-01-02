import { edition, type Desk } from './edition.ts'
import { paperBrief, project, type Brief } from '../src/lib/brief.ts'
import type { Coin } from '../src/lib/coins.ts'
import { COINS, coinOf } from '../src/lib/coins.ts'
import { checked, stripText, summarize, type Snapshots } from '../src/lib/homeStats.ts'

export type HomeEnv = Desk & {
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
    if (value?.brief && value.brief.run.symbol !== symbol) delete value.brief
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
    const response = await fetch(base + path, {
      headers: { Authorization: 'Bearer ' + env.KZAI_API_KEY, Accept: 'application/json' },
      signal: AbortSignal.timeout(15000), redirect: 'manual',
    })
    if (!response.ok) throw new Error('Record unavailable')
    return response.json()
  }
  const results = await Promise.allSettled(COINS.map(async ({ symbol }) => {
    const [latest, record] = await Promise.all([get('/crowd/latest/' + symbol), get('/crowd/record/' + symbol)])
    const next = summarize(symbol, latest, record)
    if (!next || next.date < (data[symbol]?.date ?? '')) throw new Error('Inconsistent record')
    const old = data[symbol]?.brief
    const same = old && old.run.run_id === latest.run.run_id && old.run.simulation_date === next.date ? old : undefined
    // The stored day is a projection without evidence, so a missing paper needs the day again.
    // So does one stored before the paper carried its cover story.
    const kept = same?.data && same.paper?.front !== undefined
    const [day, paper, note] = await Promise.all([
      kept ? undefined : get('/crowd/days/' + symbol + '/' + next.date).catch(() => undefined),
      kept ? undefined : get('/newspaper/' + symbol + '/' + next.date).catch(() => undefined),
      same?.note ?? edition('/field-notes/'+symbol+'/'+next.date,env)
        .then(res => res.ok ? res.json() : undefined).catch(() => undefined),
    ])
    const activity = same?.data ?? day
    let page = same?.paper
    try {
      if (!kept && paper && day?.run?.run_id === latest.run.run_id) page = paperBrief(day, paper)
    } catch { /* An unreadable paper never holds back the close. */ }
    const brief = project(symbol, next.date, {run:latest.run, data:activity, record, note, paper:page})
    if (brief) next.brief = brief
    else if (same) next.brief = same
    data[symbol] = next
  }))
  const after = JSON.stringify(data)
  if (before !== after) await env.HOME_STATS.put(key, after)
  if (results.some(r => r.status === 'rejected')) throw new Error('Incomplete home stats refresh')
}

// Bound the warm isolate cache to one rendered fragment per supported coin.
const fragments = new Map<string,{payload:string; markup:string}>()

export async function homepage(request: Request, env: HomeEnv & {
  ASSETS: { fetch(request: Request): Promise<Response> }
}, render?: (coin:Coin, brief:Brief)=>string) {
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
  const brief = data[coin.symbol]?.brief
  const stats = encodeURIComponent(JSON.stringify(data, (k,v)=> k==='brief' ? undefined : v))
  let page = await template.text()
  const editions = Object.fromEntries(COINS.flatMap(({symbol}) => {
    const item = data[symbol]?.brief
    return item ? [[symbol, item]] : []
  }))
  let attr = ''
  if (brief && render && page.includes('<article class="fn">')) {
    const payload = JSON.stringify(brief)
    const cached = fragments.get(coin.symbol)
    const markup = cached?.payload === payload ? cached.markup : render(coin,brief)
    fragments.set(coin.symbol,{payload,markup})
    // React prepends image hints when rendering this fragment independently.
    // Keep them outside the hydrated Suspense boundary.
    const article = markup.indexOf('<article class="fn">')
    if (article > 0) page = page.replace('</head>', () => markup.slice(0, article) + '</head>')
    page = page.replace(/<article class="fn">[\s\S]*?<\/article>/, () => markup.slice(Math.max(0, article)))
    attr = ' data-brief="' + encodeURIComponent(JSON.stringify(editions)) + '"'
  }
  const html = page
    .replace('id="root"', `id="root" data-arena="${coin.id}" data-stats="${stats}"${attr}`)
    .replace(/(<span data-stat="(date|days|returns)"[^>]*>)[^<]*/g,
      (_, tag, slot: keyof typeof text) => tag + text[slot])
  return new Response(request.method === 'HEAD' ? null : html, { headers })
}
