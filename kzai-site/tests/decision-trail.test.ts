import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { PersonDay } from '../src/lib/api'
import { decisionTrail } from '../src/lib/decisionTrail.ts'
import { PERSON_DAY, pick } from '../worker/public_body.ts'

const row = (over: Partial<PersonDay>): PersonDay =>
  ({
    code: 'FOMO-09', archetype: 'fomo_trader', action: 'HOLD', trigger: 'judgement', order_source: 'decision', asleep: false,
    fallback: false, order_usd: 0, requested_pct: 0, executed_pct: 0, capped: false, read: null, outlook_tomorrow: null,
    evidence: [], ...over,
  }) as PersonDay

test('what they expected, wanted and did stay three separate things', () => {
  const t = decisionTrail(row({ action: 'BUY', outlook_tomorrow: 'down', requested_pct: 30, executed_pct: 30, order_usd: 35438.8 }), '2026-12-25')
  assert.equal(t.headline, 'Expected down, still bought.')
  assert.equal(t.expected.word, 'Down')
  assert.equal(t.wanted.word, 'To buy with 30% of their cash')
  assert.equal(t.happened.word, 'Bought $35,439')
  assert.deepEqual(t.source, { kind: 'own', label: 'Own decision' })
})

test('an automatic order never reads as a view or a wish', () => {
  const t = decisionTrail(row({ action: 'SELL', trigger: 'stop_loss', order_source: 'reflex', requested_pct: 100, executed_pct: 100, order_usd: -86163 }), '2026-12-15')
  assert.equal(t.headline, 'The stop sold. Nobody asked them first.')
  assert.equal(t.expected.word, 'Not asked')
  assert.equal(t.wanted.word, 'Not asked')
  assert.equal(t.happened.word, 'Sold $86,163')
  assert.deepEqual(t.source, { kind: 'automatic', label: 'Automatic · stop' })
  assert.ok(!t.expected.known && !t.wanted.known && t.happened.known)
  const dca = decisionTrail(row({ action: 'BUY', trigger: 'dca', order_source: 'schedule', order_usd: 50 }), '2026-12-21')
  assert.equal(dca.source?.label, 'Automatic · scheduled buy')
})

test('a missing answer says why it is missing', () => {
  const asleep = decisionTrail(row({ asleep: true, order_source: 'asleep', trigger: 'none' }), '2026-12-23')
  assert.equal(asleep.expected.word, 'Not asked')
  assert.equal(asleep.source, null)
  const before = decisionTrail(row({ read: 'bearish' }), '2026-11-21').expected
  assert.equal(before.word, 'Not asked')
  assert.match(before.note, /before 22 November 2026\. Their read of that day: bearish\./)
  assert.equal(decisionTrail(row({}), '2026-12-24').expected.word, 'No answer')
  assert.equal(decisionTrail(row({ outlook_tomorrow: 'unsure' }), '2026-12-22').expected.word, 'Unsure or no answer')
  assert.equal(decisionTrail(row({ outlook_tomorrow: 'unsure' }), '2026-12-23').expected.word, 'Unsure')
})

test('only named inputs are listed, the rest is unknown', () => {
  assert.equal(decisionTrail(row({}), '2026-12-24').saw.word, 'Unknown')
  const saw = decisionTrail(row({ evidence: [
    { source: 'feed[3]', quote: 'a', value: null },
    { source: 'feed[4]', quote: 'b', value: null },
    { source: 'market.close', quote: null, value: 0.0312 },
    { source: 'my_pages.macro_economic', quote: 'c', value: null },
  ] }), '2026-12-24').saw
  assert.match(saw.word, /^2 posts from their feed, the paper’s .+ page and the close at \$0\.0312$/)
  assert.match(saw.note, /Whatever else they were shown is unknown/)
})

test('a filled size that differs from the wish says why', () => {
  const capped = decisionTrail(row({ action: 'BUY', requested_pct: 90, executed_pct: 62.42, capped: true, order_usd: 9096 }), '2026-10-06')
  assert.equal(capped.happened.note, 'Their trading limit cut it to 62%.')
  const rest = decisionTrail(row({ action: 'SELL', requested_pct: 10, executed_pct: 100, order_usd: -9499 }), '2026-11-21')
  assert.match(rest.happened.note, /too small to keep/)
  const unfilled = decisionTrail(row({ requested_pct: 70 }), '2026-10-24')
  assert.equal(unfilled.wanted.word, 'A trade of 70%')
  assert.match(unfilled.happened.note, /nothing filled/)
})

test('a crowd that stored no order source claims none', () => {
  const t = decisionTrail(row({ action: 'SELL', order_usd: -100, requested_pct: 20, executed_pct: 20 }), '2026-09-20', false)
  assert.equal(t.source?.kind, 'unknown')
  assert.equal(t.wanted.word, 'Unknown')
})

test('the public row, after the Worker trims it, draws the same trail', () => {
  const full = { ...row({ action: 'BUY', outlook_tomorrow: 'up', requested_pct: 20, executed_pct: 20, order_usd: 10, evidence: [{ source: 'market.rsi', quote: null, value: 48.1 }] }), plan: 'private' }
  assert.deepEqual(decisionTrail(pick(full, PERSON_DAY) as PersonDay, '2026-12-24'), decisionTrail(full, '2026-12-24'))
})
