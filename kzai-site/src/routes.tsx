import { publications } from './data/publications'
import { lazy, useState, type ComponentType } from 'react'

/**
 * A page in its own chunk. `preload` fetches the chunk and remembers the
 * component, so a page that mounts after it (the prerendered page being
 * hydrated) renders straight away instead of suspending: a suspend there
 * swaps the server HTML for the Suspense fallback and shifts the layout.
 */
function page(load: () => Promise<{ default: ComponentType }>) {
  let loaded: ComponentType | null = null
  const preload = () =>
    load().then((m) => {
      loaded = m.default
    })
  const Lazy = lazy(() => preload().then(() => ({ default: loaded! })))
  function Page() {
    // Fixed per mount, so a later preload never swaps the element under it.
    const [Loaded] = useState(() => loaded)
    return Loaded ? <Loaded /> : <Lazy />
  }
  return { Page, preload }
}

/**
 * The site's pages. Each is rendered to HTML at build time
 * (scripts/prerender.mjs) with skeletons where the live numbers go, and
 * gets its own share card at /og/<slug>.png. `src` finds the page's chunk
 * in Vite's manifest so the prerendered HTML can preload it.
 */
const articles = import.meta.glob<string>('./research/*.html', { query: '?raw', import: 'default' })
export const ROUTES = [
  ...publications.map(paper => ({
    path: paper.path, slug: paper.slug, src: 'src/pages/Publication.tsx', paper,
    ...page(async () => {
      const [{ Reader }, html] = await Promise.all([
        import('./pages/Publication'), articles['./research/' + paper.id + '.html'](),
      ])
      return { default: () => <Reader paper={paper} html={html} /> }
    }),
  })),
  { path: '/', slug: 'home', src: 'src/pages/Home.tsx', ...page(() => import('./pages/Home').then((m) => ({ default: m.Home }))) },
  { path: '/how-it-works', slug: 'how-it-works', src: 'src/pages/HowItWorks.tsx', ...page(() => import('./pages/HowItWorks').then((m) => ({ default: m.HowItWorks }))) },
  { path: '/today', slug: 'today', src: 'src/pages/Today.tsx', ...page(() => import('./pages/Today').then((m) => ({ default: m.Today }))) },
  { path: '/newspaper', slug: 'newspaper', src: 'src/pages/Newspaper.tsx', ...page(() => import('./pages/Newspaper').then((m) => ({ default: m.Newspaper }))) },
  { path: '/record', slug: 'record', src: 'src/pages/Record.tsx', ...page(() => import('./pages/Record').then((m) => ({ default: m.Record }))) },
  { path: '/population', slug: 'population', src: 'src/pages/Population.tsx', ...page(() => import('./pages/Population').then((m) => ({ default: m.Population }))) },
  { path: '/research', slug: 'research', src: 'src/pages/Research.tsx', ...page(() => import('./pages/Research').then((m) => ({ default: m.Research }))) },
  { path: '/kirke', slug: 'kirke', src: 'src/pages/Kirke.tsx', ...page(() => import('./pages/Kirke').then((m) => ({ default: m.Kirke }))) },
]

export const NotFoundPage = lazy(() => import('./pages/NotFound').then((m) => ({ default: m.NotFound })))

/** The share card for a path; anything not prerendered borrows the home card. */
export function ogImagePath(pathname: string): string {
  const route = ROUTES.find((r) => r.path === pathname)
  return `/og/${route ? route.slug : 'home'}.png`
}
