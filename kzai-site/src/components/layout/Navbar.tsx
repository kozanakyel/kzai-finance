import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

const pill =
  'min-h-11 items-center justify-center whitespace-nowrap rounded-full bg-ink px-6 text-[15px] font-semibold text-paper transition-colors hover:bg-terracotta'

function NavItem({ to, label, onClick }: { to: string; label: string; onClick?: () => void }) {
  const base = 'border-b-2 py-1.5 text-[15px] font-medium transition-colors'
  // Hash links (Arenas) point into the home page and are never "current".
  if (to.includes('#')) {
    return (
      <Link to={to} onClick={onClick} className={`${base} border-transparent text-ink hover:text-terracotta`}>
        {label}
      </Link>
    )
  }
  return (
    <NavLink
      to={to}
      onClick={onClick}
      className={({ isActive }) =>
        `${base} ${isActive ? 'border-terracotta text-ink' : 'border-transparent text-ink hover:text-terracotta'}`
      }
    >
      {label}
    </NavLink>
  )
}

export function Navbar() {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)

  return (
    <header className="sticky top-0 z-50 bg-bg/95 backdrop-blur-sm">
      <Container>
        <nav aria-label="Main" className="flex h-[92px] items-center gap-8 border-b border-ink">
          <Link to="/" onClick={close} aria-label={`${SITE.name} home`}>
            <Wordmark />
          </Link>

          <div className="ml-auto hidden items-center gap-7 xl:flex">
            {NAV.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} />
            ))}
          </div>

          <Link to="/today" className={`${pill} ml-auto hidden sm:inline-flex xl:ml-0`}>
            Today’s run
          </Link>

          <button
            type="button"
            className="ml-auto inline-flex size-11 items-center justify-center rounded-full border-2 border-ink sm:ml-0 xl:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            {open ? <X size={18} /> : <Menu size={18} />}
          </button>
        </nav>

        {open && (
          <div id="mobile-nav" className="flex flex-col gap-2 border-b border-ink py-5 xl:hidden">
            {NAV.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} onClick={close} />
            ))}
            <Link to="/today" onClick={close} className={`${pill} mt-3 inline-flex sm:hidden`}>
              Today’s run
            </Link>
          </div>
        )}
      </Container>
    </header>
  )
}
