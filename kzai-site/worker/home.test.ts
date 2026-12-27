import assert from 'node:assert/strict'
import { test } from 'node:test'
import { refresh } from './home.ts'
import { checked, partialText, stripText, summarize } from '../src/lib/homeStats.ts'

const date = '2026-12-26'
const stats = { date, sold: 2, bought: 5, held: 28, days: 84, crowd: null, hold: 3 }

test('reject malformed data without inventing a zero', () => {
  assert.equal(checked({ ...stats, days: -1 }), undefined)
  assert.equal(checked({ ...stats, date: '2026-02-31' }), undefined)
  assert.equal(checked({ ...stats, hold: NaN }), undefined)
  assert.equal(stripText(stats).returns, 'n/a · +3.00%')
  assert.equal(stripText().days, 'Awaiting data')
})

test('scheduled publication is atomic per arena, excludes sleepers and retains last good data', async t => {
  let stored = JSON.stringify({ ETHUSDT: stats, STRKUSDT: stats })
  const env = {
    KZAI_API_KEY: 'fixture',
    HOME_STATS: { get: async () => stored, put: async (_: string, body: string) => { stored = body } },
  }
  t.mock.method(globalThis, 'fetch', async (url: string) => {
    const symbol = url.split('/').at(-1)
    const common = { symbol, population_id: 'test', extra: 'omit-me' }
    if (symbol === 'ETHUSDT') return new Response(null, { status: 503 })
    return Response.json(url.includes('/latest/') ? {
      run: { ...common, mode: 'live', simulation_date: date, n_personas: 38,
        heads_buy: 5, heads_sell: 2, heads_hold: 31, heads_asleep: 3 },
    } : {
      record: { ...common, last_day: symbol === 'STRKUSDT' ? '2026-12-25' : date,
        n_days_scored: 84, crowd_pnl_pct: null, buy_and_hold_pct: 3 },
    })
  })
  await assert.rejects(refresh(env), /Incomplete/)
  assert.deepEqual(JSON.parse(stored), { BTCUSDT: stats, ETHUSDT: stats, STRKUSDT: stats })
})

test('empty KV can fall back to either source but never combines different closes', () => {
  const symbol = 'BTCUSDT'
  const latest = { run: { symbol, population_id: 'test', mode: 'live', simulation_date: date,
    heads_buy: 5, heads_sell: 2, heads_hold: 31, heads_asleep: 3, n_personas: 38 } } as import('../src/lib/api').CrowdLatest
  const record = { record: { symbol, population_id: 'test', last_day: '2026-12-25',
    n_days_scored: 83, crowd_pnl_pct: null, buy_and_hold_pct: 3 } } as import('../src/lib/api').CrowdRecord
  assert.equal(partialText(symbol, latest).trades, stripText(stats).trades)
  assert.equal(partialText(symbol, latest).days, 'Awaiting data')
  assert.equal(partialText(symbol, undefined, record).days, '83 days')
  assert.equal(partialText(symbol, undefined, record).date, '2026-12-25')
  assert.equal(partialText('ETHUSDT', latest).date, 'Close pending')
  assert.equal(summarize(symbol, latest, record), undefined)
  assert.equal(partialText(symbol, latest, record).days, 'Awaiting data')
})
