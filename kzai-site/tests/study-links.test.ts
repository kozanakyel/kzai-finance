/** Every evidence link names a published study and an anchor that exists on its page. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { it } from 'node:test'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

for (const page of ['HowItWorks', 'Population']) {
  it(`${page} links to parts of the studies that exist`, () => {
    const links = [...read(`../src/pages/${page}.tsx`).matchAll(/<StudyLink id="(\w+)" at="#([\w-]+)"/g)]
    assert.ok(links.length >= 5)
    for (const [, id, anchor] of links) {
      // #finding is the block above the V4.1 text, drawn by Publication.tsx.
      const html = anchor === 'finding' && id === 'v41' ? read('../src/pages/Publication.tsx') : read(`../src/research/${id}.html`)
      assert.ok(html.includes(`id="${anchor}"`), `${id}#${anchor}`)
    }
  })
}
