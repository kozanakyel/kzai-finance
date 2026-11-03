import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Navbar } from './components/layout/Navbar'
import { Footer } from './components/layout/Footer'
import { Home } from './pages/Home'
import { Today } from './pages/Today'
import { Record } from './pages/Record'
import { Population } from './pages/Population'
import { HowItWorks } from './pages/HowItWorks'
import { Research } from './pages/Research'
import { Kirke } from './pages/Kirke'
import { NotFound } from './pages/NotFound'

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
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/how-it-works" element={<HowItWorks />} />
          <Route path="/today" element={<Today />} />
          <Route path="/record" element={<Record />} />
          <Route path="/population" element={<Population />} />
          <Route path="/research" element={<Research />} />
          <Route path="/kirke" element={<Kirke />} />
          {/* Old routes: public/_redirects answers these with a 301; this covers in-app links. */}
          <Route path="/people" element={<Moved to="/population" />} />
          <Route path="/crew" element={<Moved to="/population" />} />
          <Route path="/technology" element={<Moved to="/how-it-works" />} />
          <Route path="/history" element={<Moved to="/research" />} />
          <Route path="/science" element={<Moved to="/research" />} />
          <Route path="/roadmap" element={<Moved to="/research#next" />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      <Footer />
    </>
  )
}
