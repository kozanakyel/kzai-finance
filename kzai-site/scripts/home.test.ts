import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFile } from 'node:fs/promises'
import { homepage } from '../worker/home.ts'
import { stripText } from '../src/lib/homeStats.ts'

const stats = { date: '2026-12-26', sold: 2, bought: 5, held: 28, days: 84, crowd: null, hold: 3 }

test('built coin templates match hydration slots and carry only public fields', async () => {
  for (const id of ['btc', 'eth', 'strk']) {
    const request = new Request('https://example.org/?coin=' + id)
    const ASSETS = { fetch: async (req: Request) => {
      assert.equal(new URL(req.url).pathname, '/home-' + id + '.txt')
      return new Response(await readFile('dist/home-' + id + '.txt'), {
        headers: { 'Content-Security-Policy': "script-src 'self'", ETag: 'template' },
      })
    } }
    const symbol = id.toUpperCase() + 'USDT'
    const HOME_STATS = {
      get: async () => JSON.stringify({ [symbol]: { ...stats, extra: 'omit-me' } }),
      put: async () => {},
    }
    const response = await homepage(request, { ASSETS, HOME_STATS })
    assert.equal(response.headers.get('Content-Security-Policy'), "script-src 'self'")
    assert.equal(response.headers.get('etag'), null)
    const html = await response.text()
    assert.ok(html.includes('data-arena="' + id + '"'))
    for (const value of Object.values(stripText(stats))) assert.ok(html.includes('>' + value + '</span>'))
    assert.ok(!html.includes('omit-me'))
    const empty = await homepage(request, { ASSETS })
    assert.match(await empty.text(), /Close pending/)
  }
})

test('the Field Notes first paint does not wait on a separate stylesheet', async () => {
  for (const id of ['btc', 'eth', 'strk']) {
    const html = await readFile('dist/home-' + id + '.txt', 'utf8')
    assert.match(html, /<style>[^<]*\.fn-lead/)
    assert.doesNotMatch(html, /<link rel="stylesheet"/)
    assert.match(html, /<article class="fn">/)
  }
})
