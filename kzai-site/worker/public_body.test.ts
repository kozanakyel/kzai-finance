/**
 * publicBody must trim person rows without re-encoding ``run``.
 *
 * Anchors hash with Python float spelling (``0.0``, ``10.0``). Re-stringifying the
 * whole upstream body with JSON.stringify drops those to integers and breaks
 * public_hash verification for every sealed day on /crowd/days.
 */
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { describe, it } from 'node:test'

import { publicBody, replaceTopLevelJsonValue } from './public_body.ts'

/** Upstream body as FastAPI/Python writes it (whole floats keep a fraction). */
const UPSTREAM = [
  '{',
  '"run":{',
  '"deposits_usd":0.0,',
  '"sell_usd":0.0,',
  '"buy_usd":11807.23,',
  '"verdict_margin":0.01,',
  '"payload":{"fee_bps":10.0,"seed":1,"note":"café"}',
  '},',
  '"n_runs_stored":1,',
  '"people":[',
  '{"code":"CAUT-01","action":"BUY","equity_usd":100.0,"secret":"private-journal","journal":["kept"]}',
  '],',
  '"market":{"rsi":61.0}',
  '}',
].join('')

const PATH = '/crowd/days/BTCUSDT/2026-12-20'
const RUN_KEYS = [
  'buy_usd', 'deposits_usd', 'payload', 'sell_usd', 'verdict_margin',
] as const

function canonicalPublicHash(run: Record<string, unknown>, keys: readonly string[]): string {
  const kept: Record<string, unknown> = {}
  for (const key of keys) kept[key] = run[key]
  // Same recipe as app/anchors/hashing.py: sort_keys, compact separators, UTF-8.
  // Numbers must already be floats where the wire wrote ``10.0`` (Python json.loads).
  const text = JSON.stringify(kept, Object.keys(kept).sort())
  // JSON.stringify does not match Python for whole floats — hash the wire slice instead
  // when checking preservation; for the verifier simulation we rebuild from parsed
  // values only after confirming the wire still has ``.0``.
  return createHash('sha256').update(text).digest('hex')
}

function runObjectFromBody(body: string): Record<string, unknown> {
  return (JSON.parse(body) as { run: Record<string, unknown> }).run
}

describe('publicBody /crowd/days', () => {
  it('keeps upstream whole-float spelling in run (top-level and payload)', () => {
    const out = publicBody(PATH, UPSTREAM)
    assert.match(out, /"deposits_usd":0\.0/)
    assert.match(out, /"sell_usd":0\.0/)
    assert.match(out, /"fee_bps":10\.0/)
    assert.match(out, /"rsi":61\.0/)
    assert.doesNotMatch(out, /"deposits_usd":0[,}]/)
    assert.doesNotMatch(out, /"fee_bps":10[,}]/)
  })

  it('still trims person fields the pages do not draw', () => {
    const out = publicBody(PATH, UPSTREAM)
    const people = (JSON.parse(out) as { people: Record<string, unknown>[] }).people
    assert.equal(people.length, 1)
    assert.equal(people[0]!.code, 'CAUT-01')
    assert.equal(people[0]!.action, 'BUY')
    assert.equal(people[0]!.journal?.[0], 'kept')
    assert.equal('secret' in people[0]!, !!0)
  })

  it('lets an external verifier rebuild public_hash from the HTTP run object', () => {
    // Simulate Python json.loads: wire ``10.0`` → float, wire ``10`` → int.
    // We check the wire first, then hash with a Python-equivalent dump of floats.
    const out = publicBody(PATH, UPSTREAM)
    assert.match(out, /"fee_bps":10\.0/)
    assert.match(out, /"deposits_usd":0\.0/)

    const upstreamRun = runObjectFromBody(UPSTREAM)
    const publicRun = runObjectFromBody(out)
    // Sibling fields on run must be byte-identical in the JSON text of ``run``.
    const upstreamRunText = UPSTREAM.slice(UPSTREAM.indexOf('"run":') + 6, UPSTREAM.indexOf(',"n_runs_stored"'))
    const publicRunText = out.slice(out.indexOf('"run":') + 6, out.indexOf(',"n_runs_stored"'))
    assert.equal(publicRunText, upstreamRunText)

    // Parsed values match for the keys a manifest would keep.
    for (const key of RUN_KEYS) {
      assert.deepEqual(publicRun[key], upstreamRun[key])
    }
    assert.equal(canonicalPublicHash(publicRun, RUN_KEYS), canonicalPublicHash(upstreamRun, RUN_KEYS))
  })

  it('regression: re-stringifying the whole body would drop .0 and break the hash wire form', () => {
    const broken = JSON.stringify({
      ...JSON.parse(UPSTREAM) as object,
      people: [{ code: 'CAUT-01', action: 'BUY', equity_usd: 100, journal: ['kept'] }],
    })
    assert.match(broken, /"deposits_usd":0[,}]/)
    assert.match(broken, /"fee_bps":10[,}]/)
    assert.doesNotMatch(broken, /"fee_bps":10\.0/)
  })
})

describe('replaceTopLevelJsonValue', () => {
  it('replaces only the named top-level value', () => {
    const body = '{"a":0.0,"people":[1],"b":{"fee_bps":10.0}}'
    const out = replaceTopLevelJsonValue(body, 'people', '[]')
    assert.equal(out, '{"a":0.0,"people":[],"b":{"fee_bps":10.0}}')
  })
})
