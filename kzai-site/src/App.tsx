import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Navbar } from './components/layout/Navbar'
import { Footer } from './components/layout/Footer'
import { Home } from './pages/Home'
import { Today } from './pages/Today'
import { Record } from './pages/Record'
import { People } from './pages/People'
import { Technology } from './pages/Technology'
import { History } from './pages/History'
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

export default function App() {
  return (
    <>
      <ScrollToTop />
      <Navbar />
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/today" element={<Today />} />
          <Route path="/record" element={<Record />} />
          <Route path="/people" element={<People />} />
          <Route path="/technology" element={<Technology />} />
          <Route path="/history" element={<History />} />
          {/* Old routes: public/_redirects answers these with a 301; this covers in-app links. */}
          <Route path="/science" element={<Navigate to="/history" replace />} />
          <Route path="/roadmap" element={<Navigate to="/history#next" replace />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      <Footer />
    </>
  )
}
