import { test } from 'node:test'
import assert from 'node:assert/strict'
import { counts, flowOf, outlookOf, reading, tradesOf } from '../src/lib/field.ts'
import { paperBrief, project, type Close } from '../src/lib/brief.ts'
import type { CrowdDay, Newspaper } from '../src/lib/api.ts'
import { edition } from './edition.ts'
import { refresh, homepage } from './home.ts'

test('both threshold boundaries stay neutral, missing observations are excluded', () => {
  for (const m of [.0025,.005,.01]) {
    assert.equal(reading(m,m),'neutral')
    assert.equal(reading(-m,m),'neutral')
    assert.deepEqual(counts([-m,m,0,m+.00001,-m-.00001,NaN],m),{neutral:3,bullish:1,bearish:1})
  }
})

test('the editorial proxy fails closed and never forwards unrelated fields', async t => {
  const path='/field-notes/BTCUSDT/2026-12-26'
  assert.equal((await edition(path,{})).status,404)
  t.mock.method(globalThis,'fetch',async () => Response.json({
    run_id:'run',population:'live',symbol:'BTCUSDT',date:'2026-12-26',headline:'A split outlook',
    dek:'The paper carried a story.',mail:'private',sections:{front_page:4,coin_news:3,private:10},
  }))
  const env={FIELD_NOTES_ORIGIN:'https://example.org',FIELD_NOTES_KEY:'test'}
  assert.equal((await edition(path.replace('BTC','ETH'),env)).status,404)
  assert.equal((await edition(path.replace('26-12-26','26-12-27'),env)).status,404)
  const res=await edition(path,env)
  assert.equal(res.status,200)
  const text=await res.text()
  assert.doesNotMatch(text,/private/)
  assert.deepEqual(JSON.parse(text).sections,{front_page:4,coin_news:3})
})

test('warm first HTML uses the selected public projection with zero origin requests', async t=>{
  let stored:string|null=null
  let writes=0
  const date='2026-12-26'
  const env={KZAI_API_KEY:'fixture',FIELD_NOTES_ORIGIN:'https://example.org',FIELD_NOTES_KEY:'test',
    HOME_STATS:{get:async()=>stored,put:async (_:string,s:string)=>{stored=s;writes++}},
    ASSETS:{fetch:async()=>new Response('<head></head><div id="root"><article class="fn">placeholder</article></div>')}}
  const fetcher=t.mock.method(globalThis,'fetch',async (url:string)=>{
    const [,kind,endpoint,market]=new URL(url).pathname.split('/')
    const symbol=kind==='field-notes'?endpoint:market
    const run={symbol,population_id:'test',run_id:symbol,simulation_date:date,mode:'live',n_personas:1,
      heads_buy:0,heads_sell:0,heads_hold:1,heads_asleep:0,flow_ratio:0,verdict:'neutral',verdict_margin:.01}
    if(kind==='field-notes')return Response.json({symbol,run_id:symbol,population:'test',date,headline:symbol,dek:'Nightly observations',mail:'private'})
    if(endpoint==='record')return Response.json({record:{symbol,population_id:'test',last_day:date,n_days_scored:1,crowd_pnl_pct:0,buy_and_hold_pct:0}})
    if(endpoint==='latest')return Response.json({run})
    return Response.json({run,people:[{code:'A',action:'HOLD',order_source:'decision',wallet:'private'}],messages:[{kind:'dm',from:'A',to:'A',text:'private'}]})
  })
  await refresh(env)
  await refresh(env)
  assert.equal(writes,1)
  assert.doesNotMatch(String(stored),/private/)
  const calls=fetcher.mock.callCount()
  for(const id of ['btc','eth','strk']){
    const res=await homepage(new Request('https://example.org/?coin='+id),env,(_,b)=>'<link rel="preload" as="image"/><article class="fn"><h1>'+b.note?.headline+'</h1></article>')
    const html = await res.text()
    assert.ok(html.startsWith('<head><link rel="preload" as="image"/></head>'))
    assert.ok(!html.split('</head>')[1].includes('preload'))
    assert.ok(html.includes('<h1>'+id.toUpperCase()+'USDT</h1>'))
  }
  assert.equal(fetcher.mock.callCount(),calls)
})

const close: Close = { symbol: 'BTCUSDT', simulation_date: '2026-12-31', population_id: 'live', run_id: 'run',
  heads_buy: 0, heads_sell: 0, heads_hold: 3, heads_asleep: 1, flow_ratio: 0, verdict: 'neutral', verdict_margin: .01 }
const person = (code: string, action: string, sections: string[], extra = {}) => ({ code, action, archetype: code.split('-')[0],
  order_source: 'decision', outlook_tomorrow: 'unsure', read_note: 'Note of ' + code + ' — “as stored”.', journal: 'private journal',
  evidence: sections.map(s => ({ source: 'my_pages.' + s, quote: 'a quote' })), ...extra })
const dayOf = (run: Close, people: unknown[]) => ({ run, people, messages: [] }) as unknown as CrowdDay
const printed = (headlines: Record<string, string | null>) => ({ date: '2026-12-31',
  digest: Object.fromEntries(Object.keys(headlines).map(k => [k, 'text'])),
  headlines: Object.fromEntries(Object.entries(headlines).map(([k, headline]) => [k, headline && { headline, deck: null }])),
}) as unknown as Newspaper

test('a day without trades says so, and a balanced day is not one', () => {
  const day = dayOf(close, [person('CAUT-01', 'HOLD', [], { outlook_tomorrow: 'down' }), person('CAUT-02', 'HOLD', []),
    person('CAUT-03', 'HOLD', [], { order_source: 'asleep', outlook_tomorrow: null })])
  assert.deepEqual(tradesOf(close, day), { title: 'No trades today', detail: '2 chose to hold · 1 asleep', bar: null })
  assert.equal(flowOf(close).title, 'No money moved')
  assert.equal(outlookOf(day.people).title, '1 down, 0 up')
  assert.equal(outlookOf(day.people).detail, '1 unsure · 1 asleep')
  const balanced = { ...close, heads_buy: 1, heads_sell: 1, heads_hold: 1, heads_asleep: 0 }
  assert.equal(tradesOf(balanced).title, '1 bought, 1 sold')
  assert.equal(flowOf(balanced).title, '0.000% of equity')
  assert.match(flowOf(balanced).detail, /balanced out/)
  // Without the people, nothing is claimed about what anyone chose.
  assert.equal(tradesOf(close).detail, '2 held · 1 asleep')
})

test('the paper keeps sections apart from stories and notes as written', () => {
  const day = dayOf(close, [person('CAUT-01', 'HOLD', ['macro_economic', 'front_page']), person('CAUT-02', 'HOLD', ['macro_economic']),
    person('METH-01', 'SELL', ['markets', 'feed[1]']), person('FOMO-01', 'HOLD', ['feed[1]'])])
  const paper = paperBrief(day, printed({ front_page: null, macro_economic: 'Rates', markets: 'Stocks', geopolitical_global: 'World',
    coin_news: 'Coin', market_analysis: 'Flows' }))!
  assert.deepEqual(paper.news, [{ section: 'macro_economic', headline: 'Rates', cited: 2 }, { section: 'markets', headline: 'Stocks', cited: 1 },
    { section: 'geopolitical_global', headline: 'World', cited: 0 }, { section: 'coin_news', headline: 'Coin', cited: 0 }])
  // Traders first, one person per temperament, and only sections the paper printed.
  assert.deepEqual(paper.comments.map(c => [c.code, c.sections]), [['METH-01', ['markets']], ['CAUT-01', ['front_page', 'macro_economic']]])
  assert.equal(paper.comments[0].note, 'Note of METH-01 — “as stored”.')
  assert.equal(paperBrief(day, { ...printed({ markets: 'Stocks' }), date: '2026-12-30' }), undefined)
  // The picture's caption: the stored front-page headline, else the first item, else nothing.
  const front = (headline: string | null, text: string | null) => paperBrief(day, { ...printed({ markets: 'Stocks', front_page: headline }),
    digest: { markets: 'text', front_page: text } })?.front
  assert.equal(front('Oil jumps', 'Other. Text'), 'Oil jumps')
  assert.equal(front(null, '**Strikes draw condemnation.** Detail. [wire]\n\nSecond.'), 'Strikes draw condemnation')
  assert.equal(front(null, null), null)
})

test('the projection drops a paper it cannot check and keeps the close', () => {
  const day = dayOf(close, ['A-1', 'B-1', 'C-1'].map(c => person(c, 'HOLD', ['markets'])))
  const good = paperBrief(day, printed({ markets: 'Stocks' }))!
  const kept = project('BTCUSDT', '2026-12-31', { run: close, data: day, paper: good })
  assert.deepEqual(kept?.paper, good)
  assert.doesNotMatch(JSON.stringify(kept), /private journal|a quote/)
  const foreign = { front: null, news: [], comments: [{ code: 'X-9', sections: ['markets'], note: 'elsewhere' }] }
  const without = project('BTCUSDT', '2026-12-31', { run: close, data: day, paper: foreign })
  assert.ok(without?.data)
  assert.equal(without?.paper, undefined)
  assert.equal(project('ETHUSDT', '2026-12-31', { run: close, data: day, paper: good }), undefined)
})

test('a stored close without its paper is completed once, then left alone', async t => {
  const date = '2026-12-31'
  let paperUp = false
  let stored: string | null = null
  const env = { KZAI_API_KEY: 'fixture', HOME_STATS: { get: async () => stored, put: async (_: string, s: string) => { stored = s } } }
  const fetcher = t.mock.method(globalThis, 'fetch', async (url: string) => {
    const [, kind, endpoint, market] = new URL(url).pathname.split('/')
    if (kind === 'newspaper') return paperUp ? Response.json(printed({ markets: 'Stocks of ' + endpoint })) : new Response(null, { status: 503 })
    const run = { ...close, symbol: market, run_id: market, mode: 'live', n_personas: 3, heads_asleep: 0 }
    if (endpoint === 'record') return Response.json({ record: { symbol: market, population_id: 'live', last_day: date, n_days_scored: 1, crowd_pnl_pct: 0, buy_and_hold_pct: 0 } })
    return Response.json(endpoint === 'latest' ? { run } : dayOf(run, ['A-1', 'B-1', 'C-1'].map(c => person(c, 'HOLD', ['markets']))))
  })
  const papers = () => Object.values(JSON.parse(stored!) as Record<string, { brief: { data?: unknown; paper?: { news: { headline: string }[] } } }>)
  await refresh(env)
  assert.ok(papers().every(s => s.brief.data && !s.brief.paper))
  paperUp = true
  await refresh(env)
  assert.deepEqual(papers().map(s => s.brief.paper?.news[0].headline), ['BTC', 'ETH', 'STRK'].map(c => `Stocks of ${c}USDT`))
  const before = fetcher.mock.callCount()
  await refresh(env)
  assert.equal(fetcher.mock.callCount() - before, 6)
  // A paper stored before it carried the cover story is read once more.
  const old = JSON.parse(stored!)
  for (const s of Object.values(old) as { brief: { paper: { front?: unknown } } }[]) delete s.brief.paper.front
  stored = JSON.stringify(old)
  await refresh(env)
  assert.equal(fetcher.mock.callCount() - before, 18)
})
