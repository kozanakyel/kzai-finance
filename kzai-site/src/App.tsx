import { Suspense, useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Navbar } from './components/layout/Navbar'
import { Footer } from './components/layout/Footer'
import { NotFoundPage, ROUTES } from './routes'

function ScrollToTop() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (!hash) {
      window.scrollTo(0, 0)
      return
    }
    // After a client-side route change the browser won't resolve the hash
    // itself — the target only exists once the new page has rendered.
    document.getElementById(hash.slice(1))?.scrollIntoView()
  }, [pathname, hash])
  return null
}

/** An old path that now lives elsewhere: keep the query and the hash. */
function Moved({ to }: { to: string }) {
  const { search, hash } = useLocation()
  const [path, toHash] = to.split('#')
  return <Navigate to={`${path}${search}${toHash ? `#${toHash}` : hash}`} replace />
}

export default function App() {
  return (
    <>
      <a
        href="#main"
        className="sr-only z-[60] rounded-full bg-ink px-5 py-3 text-paper focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <ScrollToTop />
      <Navbar />
      <main id="main">
        {/* Navigations run in a transition, so the old page stays up while
            the next one's chunk loads; the fallback only shows on a cold
            load of a route that was not prerendered. */}
        <Suspense fallback={<div className="min-h-[70vh]" />}>
          <Routes>
            {ROUTES.map(({ path, Page }) => (
              <Route key={path} path={path} element={<Page />} />
            ))}
            {/* Old routes: public/_redirects answers these with a 301; this covers in-app links. */}
            <Route path="/people" element={<Moved to="/population" />} />
            <Route path="/crew" element={<Moved to="/population" />} />
            <Route path="/technology" element={<Moved to="/how-it-works" />} />
            <Route path="/history" element={<Moved to="/research" />} />
            <Route path="/science" element={<Moved to="/research" />} />
            <Route path="/roadmap" element={<Moved to="/research#next" />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </Suspense>
      </main>
      <Footer />
    </>
  )
}
