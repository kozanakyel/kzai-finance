import { useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

export function Navbar() {
  const [open, setOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `text-sm transition-colors ${
      isActive ? 'text-ink' : 'text-ink-dim hover:text-ink'
    }`

  return (
    <header
      className={`sticky top-0 z-50 border-b transition-colors ${
        scrolled
          ? 'border-line/70 bg-bg/85 backdrop-blur-md'
          : 'border-transparent bg-transparent'
      }`}
    >
      <Container>
        <nav className="flex h-16 items-center justify-between gap-6">
          <Link to="/" onClick={() => setOpen(false)} aria-label={SITE.name}>
            <Wordmark />
          </Link>

          <div className="hidden items-center gap-8 sm:flex">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} className={linkClass} end>
                {item.label}
              </NavLink>
            ))}
            <a
              href={`mailto:${SITE.contactEmail}`}
              className="num rounded-md border border-signature/40 bg-signature/10 px-3 py-1.5 text-xs font-medium uppercase tracking-wider text-signature transition-colors hover:bg-signature/20"
            >
              Get in touch
            </a>
          </div>

          <button
            type="button"
            className="text-ink-dim transition-colors hover:text-ink sm:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </nav>

        {open && (
          <div className="flex flex-col gap-4 border-t border-line/60 py-5 sm:hidden">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={linkClass}
                onClick={() => setOpen(false)}
                end
              >
                {item.label}
              </NavLink>
            ))}
            <a
              href={`mailto:${SITE.contactEmail}`}
              className="num text-sm text-signature"
            >
              Get in touch
            </a>
          </div>
        )}
      </Container>
    </header>
  )
}
