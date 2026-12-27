/**
 * Report II and III used to cite the retired Supabase article bucket. The live
 * papers are on papers.kzai.org; this check keeps the old host from returning.
 */
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { describe, it } from 'node:test'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const SITE = join(HERE, '..', '..')
const DEAD = 'gumcnueyyxpmruwymehz.supabase.co'
const V1 = 'https://papers.kzai.org/kzai-v1-postmortem-v1.0.pdf'
const V2 = 'https://papers.kzai.org/kzai-v2-postmortem-v1.0.pdf'

function read(rel: string): string {
  return readFileSync(join(SITE, rel), 'utf8')
}

describe('research PDF citations', () => {
  it('replaces the dead Supabase links in Report II and III, href and visible text alike', () => {
    const v2 = read('src/research/v2.html')
    const v3 = read('src/research/v3.html')
    assert.ok(!v2.includes(DEAD))
    assert.ok(!v3.includes(DEAD))
    assert.ok(v2.includes(`href="${V1}"`))
    assert.ok(v2.includes(`>${V1}<`))
    assert.ok(v3.includes(`href="${V1}"`))
    assert.ok(v3.includes(`>${V1}<`))
    assert.ok(v3.includes(`href="${V2}"`))
    assert.ok(v3.includes(`>${V2}<`))
  })

  it('leaves no dead Supabase PDF link anywhere in kzai-site', () => {
    const leftover: string[] = []
    const walk = (dir: string) => {
      for (const entry of readdirSync(dir, { withFileTypes: true })) {
        if (entry.name === 'node_modules' || entry.name === 'dist' || entry.name === 'dist-ssr') continue
        const path = join(dir, entry.name)
        if (entry.isDirectory()) walk(path)
        else if (/\.(html|txt|ts|tsx|md|json)$/.test(entry.name) && !entry.name.endsWith('.test.ts')) {
          const text = readFileSync(path, 'utf8')
          if (text.includes(DEAD) || text.includes('supabase.co/storage/v1/object/public/articles/')) leftover.push(path)
        }
      }
    }
    walk(SITE)
    assert.deepEqual(leftover, [])
  })
})
