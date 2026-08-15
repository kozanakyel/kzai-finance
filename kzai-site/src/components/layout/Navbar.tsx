import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

/** Ink-dark editorial header, always solid — the one permanently dark
    surface on the paper theme. */
export function Navbar() {
  const [open, setOpen] = useState(false)

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `text-[13px] tracking-[0.02em] transition-colors ${
      isActive ? 'text-paper' : 'text-paper-dim hover:text-paper'
    }`

  return (
    <header className="sticky top-0 z-50 bg-ink text-paper">
      <Container>
        <nav className="flex h-[72px] items-center justify-between gap-6">
          <Link to="/" onClick={() => setOpen(false)} aria-label={SITE.name}>
            <Wordmark onDark />
          </Link>

          <div className="hidden items-center gap-8 sm:flex">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} className={linkClass} end>
                {item.label}
              </NavLink>
            ))}
            <a
              href={`mailto:${SITE.contactEmail}`}
              className="num border border-signature-soft px-4 py-2.5 text-[11px] uppercase tracking-[0.14em] text-signature-soft transition-colors hover:bg-signature-soft hover:text-ink"
            >
              Get in touch
            </a>
          </div>

          <button
            type="button"
            className="text-paper-dim transition-colors hover:text-paper sm:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </nav>

        {open && (
          <div className="flex flex-col gap-4 border-t border-paper/15 py-5 sm:hidden">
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
              className="num text-sm text-signature-soft"
            >
              Get in touch
            </a>
          </div>
        )}
      </Container>
    </header>
  )
}
