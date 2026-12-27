import { StrictMode } from 'react'
import { renderToString } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import App from './App.tsx'
import { HeadContext, type Head } from './hooks/usePageMeta'
import { ROUTES } from './routes'

export { ROUTES }
export { citationTags } from './data/publications'
export { SITE } from './data/site'

/**
 * Build-time render of one route (scripts/prerender.mjs). No effect runs
 * here and useApi starts every request as loading, so the HTML holds the
 * placeholders. The home Worker fills dated slots before hydration.
 *
 * renderToString rather than react-dom/static's prerender: prerender
 * outlines large Suspense boundaries into a fallback plus a swap script,
 * which then fails to hydrate. With the page preloaded nothing suspends,
 * so the plain string render is complete.
 */
export async function render(url: string): Promise<{ html: string; head: Head | undefined }> {
  const sink: { head?: Head } = {}
  // Render the page itself, as the hydrating client will, not a suspended lazy.
  await ROUTES.find((r) => r.path === url.split('?')[0])?.preload()
  const html = renderToString(
    <StrictMode>
      <HeadContext value={sink}>
        <StaticRouter location={url}>
          <App />
        </StaticRouter>
      </HeadContext>
    </StrictMode>,
  )
  return { html, head: sink.head }
}
