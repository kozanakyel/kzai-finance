import { test } from 'node:test'
import assert from 'node:assert/strict'
import { counts, reading } from '../src/lib/field.ts'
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
    dek:'The paper carried a story.',mail:'private',sections:{coin_news:3,private:10},
  }))
  const env={FIELD_NOTES_ORIGIN:'https://example.org',FIELD_NOTES_KEY:'test'}
  assert.equal((await edition(path.replace('BTC','ETH'),env)).status,404)
  assert.equal((await edition(path.replace('26-12-26','26-12-27'),env)).status,404)
  const res=await edition(path,env)
  assert.equal(res.status,200)
  assert.doesNotMatch(await res.text(),/private/)
})

test('warm first HTML uses the selected public projection with zero origin requests', async t=>{
  let stored:string|null=null
  let writes=0
  const date='2026-12-26'
  const env={KZAI_API_KEY:'fixture',FIELD_NOTES_ORIGIN:'https://example.org',FIELD_NOTES_KEY:'test',
    HOME_STATS:{get:async()=>stored,put:async (_:string,s:string)=>{stored=s;writes++}},
    ASSETS:{fetch:async()=>new Response('<div id="root"><article class="fn">placeholder</article></div>')}}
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
    const res=await homepage(new Request('https://example.org/?coin='+id),env,(_,b)=>'<h1>'+b.note?.headline+'</h1>')
    assert.ok((await res.text()).includes('<h1>'+id.toUpperCase()+'USDT</h1>'))
  }
  assert.equal(fetcher.mock.callCount(),calls)
})
