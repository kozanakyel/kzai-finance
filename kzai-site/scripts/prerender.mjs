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

const { render, ROUTES, SITE } = await import(pathToFileURL(join(root, 'dist-ssr', 'entry-server.js')).href)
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

// Brand kit palette (src/index.css) and fonts.
const C = {
  bone: '#f2e9d8',
  ink: '#17120e',
  inkDim: '#4a4038',
  sea: '#23465a',
  terracotta: '#c2552b',
}
const font = (pkg, file) => readFile(require.resolve(`${pkg}/files/${file}`))
const fonts = [
  { name: 'Fraunces', weight: 600, style: 'normal', data: await font('@fontsource/fraunces', 'fraunces-latin-600-normal.woff') },
  { name: 'Inter', weight: 400, style: 'normal', data: await font('@fontsource/inter', 'inter-latin-400-normal.woff') },
  { name: 'Plex Mono', weight: 500, style: 'normal', data: await font('@fontsource/ibm-plex-mono', 'ibm-plex-mono-latin-500-normal.woff') },
  { name: 'Marcellus', weight: 400, style: 'normal', data: await font('@fontsource/marcellus', 'marcellus-latin-400-normal.woff') },
]
const svgUri = (svg) => `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`
const seal = svgUri(await readFile(join(root, 'public', 'brand', 'crew-full-icon-circle-sea.svg'), 'utf8'))
// The footer's Greek key band, drawn at card width.
const meander = svgUri(
  `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="40" viewBox="0 0 800 26.67">` +
    `<rect width="800" height="26.67" fill="${C.terracotta}"/>` +
    Array.from({ length: 19 }, (_, i) => `<path transform="translate(${i * 44} 0)" d="M2 20H34V6H16V14H26" fill="none" stroke="${C.bone}" stroke-width="3"/>`).join('') +
    `</svg>`,
)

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
      logo: `${SITE.origin}/brand/crew-app-icon-sea-512.png`,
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

/** One route's card: seal and wordmark, the page name, its description. */
async function card({ name, description }, path) {
  const title = name ?? SITE.slogan
  const tree = h('div', { width: 1200, height: 630, display: 'flex', flexDirection: 'column', background: C.bone, color: C.ink }, [
    h('div', { display: 'flex', flexDirection: 'column', flexGrow: 1, padding: '64px 80px 48px' }, [
      h('div', { display: 'flex', alignItems: 'center', justifyContent: 'space-between' }, [
        h('div', { display: 'flex', alignItems: 'center', gap: 24 }, [
          { type: 'img', props: { src: seal, width: 88, height: 88 } },
          h('div', { fontFamily: 'Marcellus', fontSize: 52, letterSpacing: '0.14em', lineHeight: 1 }, SITE.wordmark),
        ]),
        h('div', { fontFamily: 'Plex Mono', fontSize: 22, letterSpacing: '0.08em', textTransform: 'uppercase', color: C.sea }, `kzai.org${path === '/' ? '' : path}`),
      ]),
      h('div', { display: 'flex', flexDirection: 'column', marginTop: 'auto', gap: 22 }, [
        h('div', { fontFamily: 'Plex Mono', fontSize: 22, letterSpacing: '0.08em', textTransform: 'uppercase', color: C.sea }, SITE.tagline),
        h('div', { fontFamily: 'Fraunces', fontSize: name ? 88 : 80, lineHeight: 1.04, letterSpacing: '-0.015em' }, title),
        h('div', { fontFamily: 'Inter', fontSize: 28, lineHeight: 1.4, color: C.inkDim, maxWidth: 1000, lineClamp: 3 }, description),
      ]),
    ]),
    { type: 'img', props: { src: meander, width: 1200, height: 40 } },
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
  const chunk = manifest[route.src]
  if (!chunk) throw new Error(`prerender: no chunk for ${route.src} in the Vite manifest`)
  const entry = manifest['index.html'].file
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
    `  <meta property="og:url" content="${esc(head.url)}" />\n    <link rel="canonical" href="${esc(head.url)}" />\n    ${jsonLdTag}\n    ${preload}\n  </head>`,
  )
  out = setTag(out, '<div id="root"></div>', `<div id="root" data-route="${route.path}">${html}</div>`)
  return out
}

await mkdir(join(dist, 'og'), { recursive: true })
for (const route of ROUTES) {
  const { html, head } = await render(route.path)
  if (!head) throw new Error(`prerender: ${route.path} rendered without calling usePageMeta`)
  // `<!--$!-->` marks a boundary that rendered its fallback: the page suspended.
  if (html.includes('<!--$!-->') || html.includes('<!--$?-->')) {
    throw new Error(`prerender: ${route.path} suspended during the server render`)
  }
  const file = route.path === '/' ? 'index.html' : `${route.path.slice(1)}.html`
  await writeFile(join(dist, file), page(route, html, head))
  await writeFile(join(dist, 'og', `${route.slug}.png`), await card(head, route.path))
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
