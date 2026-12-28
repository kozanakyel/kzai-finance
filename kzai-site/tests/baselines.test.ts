import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { CrowdScorecard, ScoredDay } from '../src/lib/api'
import { callCounts } from '../src/lib/baselines.ts'

const day = (verdict: ScoredDay['verdict'], next_move_pct: number, mode: string): ScoredDay => ({
  date: '2026-10-01', verdict, mode, day_move_pct: null, next_move_pct,
  hit: verdict === 'neutral' ? null : verdict === 'bullish' ? next_move_pct > 0 : next_move_pct < 0,
})
const card = (days: ScoredDay[]) => ({ days, neutral: { n: 0, flat: 0, band_pct: 1 } }) as unknown as CrowdScorecard

const days = [
  day('bullish', 0.4, 'replay'), // right by sign, wrong box: the move stayed inside the band
  day('neutral', -2, 'replay'), // not a call, so always "down" gets no credit for it
  day('bearish', -3, 'live'), // right both ways
  day('bullish', -1.5, 'live'), // wrong, and "down" was right
  day('neutral', 1, 'live'), // the band edge is still neutral
  day('bearish', 0, 'live'), // no move: nobody was right by sign
]

test('always "down" is counted on the call days only, always "neutral" on every day', () => {
  const [all] = callCounts(card(days))
  assert.deepEqual(all, { scope: 'all', days: 6, calls: 4, hits: 2, alwaysDown: 2, bandHits: 2, alwaysNeutral: 3 })
})

test('live and replayed days are counted apart, live first, and add up', () => {
  const [all, live, replay, ...rest] = callCounts(card(days))
  assert.equal(rest.length, 0)
  assert.deepEqual([live.scope, replay.scope], ['live', 'replay'])
  assert.deepEqual([live.calls, live.days, replay.calls, replay.days], [3, 4, 1, 2])
  for (const k of ['days', 'calls', 'hits', 'alwaysDown', 'bandHits', 'alwaysNeutral'] as const) assert.equal(live[k] + replay[k], all[k])
})

test('one mode is not split, and an empty card counts nothing', () => {
  assert.equal(callCounts(card(days.filter((d) => d.mode === 'live'))).length, 1)
  assert.deepEqual(callCounts(card([])).map((c) => [c.days, c.calls]), [[0, 0]])
})
