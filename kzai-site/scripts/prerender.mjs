/**
 * Last build step (`npm run build`): render each static route to HTML and
 * draw its 1200×630 share card.
 *
 * Reads the client build in ./dist and the server build in ./dist-ssr.
 * Writes dist/index.html for `/` and dist/<route>.html for the rest — the
 * form Cloudflare's asset handling serves at /<route> without a trailing
 * slash redirect — plus dist/og/<slug>.png, dist/sitemap.xml and
 * dist/404.html, which Cloudflare serves with a 404 status for any path
 * that is not one of these pages.
 *
 * The HTML holds skeletons where the live numbers go: useApi starts every
 * request as loading and no effect runs in a server render.
 */
import { createHash } from 'node:crypto'
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import satori from 'satori'
import { Resvg } from '@resvg/resvg-js'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const dist = join(root, 'dist')
const require = createRequire(import.meta.url)

const { render, ROUTES, SITE, citationTags } = await import(pathToFileURL(join(root, 'dist-ssr', 'entry-server.js')).href)
const manifest = JSON.parse(await readFile(join(dist, '.vite', 'manifest.json'), 'utf8'))

// The stylesheet goes inline: it is the only request that blocks the first
// paint, and after the first page every navigation is client-side, so a
// cached copy would rarely be reused. Its url()s are root-absolute.
const [cssFile] = manifest['index.html'].css
const css = await readFile(join(dist, cssFile), 'utf8')
const template = (await readFile(join(dist, 'index.html'), 'utf8')).replace(
  `<link rel="stylesheet" crossorigin href="/${cssFile}">`,
  () => `<style>${css.replace(/<\/style/gi, '<\\/style')}</style>`,
)
if (template.includes(`/${cssFile}`)) throw new Error('prerender: could not inline the stylesheet')

// Brand v2 palette (brand/tokens/tokens.json) and fonts. The cards are night: black ground, bone ink,
// the halftone medallion and KZAI's light sea for the one accent.
const C = {
  ground: '#0a0a0a',
  bone: '#f2e9d8',
  boneDim: 'rgba(242,233,216,0.66)',
  seaLight: '#7fb2cc',
}
const font = (pkg, file) => readFile(require.resolve(`${pkg}/files/${file}`))
const fonts = [
  { name: 'Oswald', weight: 300, style: 'normal', data: await font('@fontsource/oswald', 'oswald-latin-300-normal.woff') },
  { name: 'Mona Sans', weight: 400, style: 'normal', data: await font('@fontsource/mona-sans', 'mona-sans-latin-400-normal.woff') },
  { name: 'Plex Mono', weight: 500, style: 'normal', data: await font('@fontsource/ibm-plex-mono', 'ibm-plex-mono-latin-500-normal.woff') },
]
const svgUri = (svg) => `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`
const seal = svgUri(await readFile(join(root, 'public', 'brand', 'kzai-medallion.svg'), 'utf8'))

// Who publishes the site, for search engines and agents: schema.org
// Organization and WebSite as JSON-LD in every prerendered page's head. It is
// data, not code, and needs no JavaScript; the CSP still names its hash in
// script-src (added to dist/_headers below), so no browser flags it.
const jsonLd = JSON.stringify({
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'Organization',
      '@id': `${SITE.origin}/#organization`,
      name: SITE.name,
      url: `${SITE.origin}/`,
      logo: `${SITE.origin}/brand/kzai-icon-512.png`,
      description: SITE.description,
    },
    {
      '@type': 'WebSite',
      '@id': `${SITE.origin}/#website`,
      name: SITE.name,
      url: `${SITE.origin}/`,
      description: SITE.description,
      inLanguage: 'en',
      publisher: { '@id': `${SITE.origin}/#organization` },
    },
  ],
}).replace(/</g, '\\u003c')
const jsonLdTag = `<script type="application/ld+json">${jsonLd}</script>`
const jsonLdHash = `'sha256-${createHash('sha256').update(jsonLd, 'utf8').digest('base64')}'`

const h = (type, style, children) => ({ type, props: { style, children } })

/** One route's card: wordmark, the page name, its description, the halftone medallion on the right. */
async function card({ name, description }, path, paper) {
  const title = paper?.headline ?? name ?? SITE.slogan
  const cover = paper && await readFile(join(root, 'scripts', 'covers', paper.id + '.jpg'))
  const tree = h('div', { width: 1200, height: 630, display: 'flex', background: C.ground, color: C.bone }, [
    h('div', { display: 'flex', flexDirection: 'column', flexGrow: 1, width: 760, padding: '64px 0 56px 80px' }, [
      h('div', { display: 'flex', alignItems: 'center', justifyContent: 'space-between' }, [
        h('div', { fontFamily: 'Oswald', fontSize: 52, letterSpacing: '0.22em', lineHeight: 1 }, SITE.wordmark),
        h('div', { fontFamily: 'Plex Mono', fontSize: 20, letterSpacing: '0.08em', textTransform: 'uppercase', color: C.seaLight }, paper ? paper.label : `kzai.org${path === '/' ? '' : path}`),
      ]),
      h('div', { display: 'flex', flexDirection: 'column', marginTop: 'auto', gap: 22 }, [
        h('div', { width: 120, height: 4, background: C.seaLight }, []),
        h('div', { fontFamily: 'Oswald', fontSize: paper ? 72 : name ? 92 : 76, lineHeight: 1.02, letterSpacing: '-0.01em' }, title),
        h('div', { fontFamily: 'Mona Sans', fontSize: 26, lineHeight: 1.4, color: C.boneDim, maxWidth: 680, lineClamp: 3 }, description),
      ]),
    ]),
    h('div', { display: 'flex', alignItems: 'center', justifyContent: 'center', width: 440, paddingRight: 60 }, [
      { type: 'img', props: { src: cover ? 'data:image/jpeg;base64,' + cover.toString('base64') : seal, width: 360, height: cover ? 267 : 360 } },
    ]),
  ])
  const svg = await satori(tree, { width: 1200, height: 630, fonts })
  return new Resvg(svg, { fitTo: { mode: 'width', value: 1200 } }).render().asPng()
}

const esc = (s) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Replace one tag of the template; a function keeps `$` in the page text literal. */
function setTag(html, pattern, replacement) {
  const found = typeof pattern === 'string' ? html.includes(pattern) : pattern.test(html)
  if (!found) throw new Error(`prerender: index.html has no ${pattern}`)
  return html.replace(pattern, () => replacement)
}

function page(route, html, head) {
  const paper = route.paper
  const citations = paper ? Object.entries(citationTags(paper, head.url))
    .map(([key, value]) => `<meta name="${key}" content="${esc(value)}" />`).join('\n    ') : ''
  const chunk = manifest[route.src]
  if (!chunk) throw new Error(`prerender: no chunk for ${route.src} in the Vite manifest`)
  const entry = manifest['index.html'].file
  const styles = (chunk.css ?? []).map(f => `<link rel="stylesheet" crossorigin href="/${f}" />`).join('\n    ')
  const preload = [chunk.file, ...(chunk.imports ?? []).map((k) => manifest[k].file)]
    .filter((f) => f !== entry)
    .map((f) => `<link rel="modulepreload" crossorigin href="/${f}" />`)
    .join('\n    ')

  let out = template
  out = setTag(out, /<title>[^<]*<\/title>/, `<title>${esc(head.title)}</title>`)
  out = setTag(out, /<meta\s+name="description"\s+content="[^"]*"\s*\/>/, `<meta name="description" content="${esc(head.description)}" />`)
  out = setTag(out, /<meta property="og:title" content="[^"]*" \/>/, `<meta property="og:title" content="${esc(head.title)}" />`)
  out = setTag(out, /<meta\s+property="og:description"\s+content="[^"]*"\s*\/>/, `<meta property="og:description" content="${esc(head.description)}" />`)
  out = setTag(out, /<meta property="og:image" content="[^"]*" \/>/, `<meta property="og:image" content="${esc(head.image)}" />`)
  out = setTag(
    out,
    '</head>',
    `  <meta property="og:url" content="${esc(head.url)}" />\n    <link rel="canonical" href="${esc(head.url)}" />\n    ${jsonLdTag}\n    ${citations}\n    ${styles}\n    ${preload}\n  </head>`,
  )
  out = setTag(out, '<div id="root"></div>', `<div id="root" data-route="${route.path}">${html}</div>`)
  return out
}

await mkdir(join(dist, 'og'), { recursive: true })
for (const route of ROUTES) {
  const { html, head } = await render(route.path)
  if (!head) throw new Error(`prerender: ${route.path} rendered without calling usePageMeta`)
  if (route.paper) {
    for (const [, src] of html.matchAll(/<img [^>]*src="(\/research\/[^"]+)"/g)) {
      await readFile(join(dist, src))
    }
    if (!html.includes('itemprop="articleBody"') && !html.includes('itemProp="articleBody"')) {
      throw new Error('Missing article body: ' + route.path)
    }
  }
  if (html.includes('<!--$!-->') || html.includes('<!--$?-->')) {
    throw new Error(`prerender: ${route.path} suspended during the server render`)
  }
  const file = route.path === '/' ? 'index.html' : `${route.path.slice(1)}.html`
  await mkdir(dirname(join(dist, file)), { recursive: true })
  await writeFile(join(dist, file), page(route, html, head))
  if (route.path === '/') {
    // Plain text assets avoid redirects and can't execute as alternate HTML pages.
    for (const coin of ['btc', 'eth', 'strk']) {
      const variant = coin === 'btc' ? html : (await render('/?coin=' + coin)).html
      await writeFile(join(dist, 'home-' + coin + '.txt'), page(route, variant, head))
    }
  }
  await writeFile(join(dist, 'og', `${route.slug}.png`), await card(head, route.path, route.paper))
  console.log(`prerendered ${route.path} → dist/${file}, dist/og/${route.slug}.png`)
}

// Every other path gets this with a 404 status (wrangler.jsonc,
// not_found_handling "404-page"): the bare app shell, which renders the
// NotFound page client-side. noindex so it never lands in search results.
let notFound = setTag(template, /<title>[^<]*<\/title>/, '<title>Page not found · KZAI</title>')
notFound = setTag(notFound, '</head>', '  <meta name="robots" content="noindex" />\n  </head>')
await writeFile(join(dist, '404.html'), notFound)
console.log('wrote dist/404.html')

const urls = ROUTES.map((r) => `  <url><loc>${SITE.origin}${r.path}</loc></url>`)
await writeFile(
  join(dist, 'sitemap.xml'),
  ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', ...urls, '</urlset>', ''].join('\n'),
)

// public/_headers is copied to dist as is: allow the JSON-LD block by its hash.
const headersFile = join(dist, '_headers')
const headers = await readFile(headersFile, 'utf8')
if ((headers.match(/script-src 'self'/g) ?? []).length !== 1) throw new Error("prerender: _headers needs exactly one script-src 'self'")
await writeFile(headersFile, headers.replace("script-src 'self'", () => `script-src 'self' ${jsonLdHash}`))
console.log(`added the JSON-LD hash ${jsonLdHash} to dist/_headers`)

// The manifest was only for this step; it should not ship as an asset.
await rm(join(dist, '.vite'), { recursive: true, force: true })
