import assert from 'node:assert/strict'
import { test } from 'node:test'
import { temporary, empty, usable } from '../src/lib/homeRead.ts'

test('only an explicit record absence is empty', () => {
  const error = { status: 'error' as const, httpStatus: 404, detail: 'no crowd runs stored for BTCUSDT/test' }
  assert.ok(empty(error))
  assert.ok(empty({ ...error, detail: 'no personas stored for test' }))
  assert.ok(!empty({ ...error, detail: 'not found' }))
  assert.ok(!empty({ ...error, httpStatus: 503 }))
  assert.ok(!empty({ status: 'loading' }))
})

test('retry transient reads only', () => {
  for (const status of [null, 408, 500, 502, 503, 504]) assert.ok(temporary(status))
  for (const status of [401, 403, 404, 429]) assert.ok(!temporary(status))
})

test('an empty roster is valid, a missing or foreign roster is not', () => {
  const path = '/crowd/people/BTCUSDT'
  assert.ok(usable(path, { symbol: 'BTCUSDT', people: [] }))
  assert.ok(!usable(path, { symbol: 'ETHUSDT', people: [] }))
  assert.ok(!usable(path, null))
  assert.ok(!usable(path, { symbol: 'BTCUSDT' }))
})
