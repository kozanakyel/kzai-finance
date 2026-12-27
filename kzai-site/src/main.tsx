import { StrictMode } from 'react'
import { createRoot, hydrateRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './index.css'
import App from './App.tsx'
import { ROUTES } from './routes'

const root = document.getElementById('root')!
const app = (
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>
)

// The Worker also serves prerendered coin variants for the homepage. Hydrate
// that HTML when it was made for this page; with `?population=` the links
// and labels differ, so render fresh (createRoot replaces the old markup).
// index.html empties #root before this runs when it holds another route.
const route = ROUTES.find((r) => r.path === root.dataset.route)
const homeVariant = route?.path === '/' && root.dataset.arena &&
  window.location.search === '?coin=' + root.dataset.arena
if (route && root.hasChildNodes() && (!window.location.search || homeVariant)) {
  // Load the page's chunk first so hydration never suspends on it.
  route.preload().then(
    () => hydrateRoot(root, app),
    () => createRoot(root).render(app),
  )
} else {
  createRoot(root).render(app)
}
