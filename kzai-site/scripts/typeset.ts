import { readFile } from 'node:fs/promises'
import katex from 'katex'
import type { Plugin } from 'vite'

// Compile the research fragments before Vite's raw loader, for both SSR and hydration.
// Keep semantic MathML for screen readers. Fail the build on missing or invalid TeX.
export function typeset(): Plugin {
  return {
    name: 'typeset-publications',
    enforce: 'pre',
    async load(id) {
      const [file, query] = id.split('?')
      if (!file.includes('/src/research/') || !file.endsWith('.html') || !new URLSearchParams(query).has('raw')) return
      this.addWatchFile(file)
      const source = await readFile(file, 'utf8')
      const html = source.replace(/<math\b[^>]*>[\s\S]*?<\/math>/g, (math) => {
        const tex = math.match(/<annotation encoding="application\/x-tex">([\s\S]*?)<\/annotation>/)?.[1]
        if (!tex) throw new Error('Missing TeX annotation in ' + file)
        const displayMode = math.includes('display="block"')
        const formula = katex.renderToString(tex.replaceAll('&lt;', '<').replaceAll('&gt;', '>').replaceAll('&amp;', '&'), {
          displayMode, throwOnError: true, trust: false,
        })
        return displayMode ? '<span class="formula-scroll">' + formula + '</span>' : formula
      })
      return 'export default ' + JSON.stringify(html)
    },
  }
}
