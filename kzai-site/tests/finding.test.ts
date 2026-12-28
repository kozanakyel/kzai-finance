/** The short V4.1 finding must keep the numbers of the result file it links to. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { it } from 'node:test'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

it('states the exposed-reader result with its interval and working links', () => {
  const file = read('../../research/society-exam/results/pilot_c.json')
  const { leader } = JSON.parse(file)
  const [mean, low, high] = [leader.mean, leader.low, leader.high].map((x: number) => (x * 100).toFixed(1))
  const source = read('../src/data/publications.ts')
  assert.equal(leader.nights, 10)
  assert.equal(source.split(`${mean} p`).length - 1, 2)
  assert.equal(source.split(`(95% interval ${low} to ${high})`).length - 1, 2)

  const method = source.match(/method: '#([^']+)'/)![1]
  assert.ok(read('../src/research/v41.html').includes(`id="${method}"`))

  const [, from, to] = source.match(/pilot_c\.json#L(\d+)-L(\d+)/)!
  const lines = file.split('\n').slice(Number(from) - 1, Number(to))
  assert.match(lines[0], /"leader": \{/)
  assert.match(lines.at(-1)!, /^ \}/)
})
