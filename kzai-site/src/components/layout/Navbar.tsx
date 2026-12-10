import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

const pill =
  'min-h-11 items-center justify-center whitespace-nowrap bg-paper px-5 font-sans text-[13px] font-medium uppercase tracking-[0.14em] [font-stretch:75%] text-black transition-colors hover:bg-sea-light'

function NavItem({ to, label, onClick }: { to: string; label: string; onClick?: () => void }) {
  const base = 'border-b py-1.5 font-sans text-[13px] font-medium uppercase tracking-[0.14em] [font-stretch:75%] transition-colors'
  // Hash links point into another page and are never "current".
  if (to.includes('#')) {
    return (
      <Link to={to} onClick={onClick} className={`${base} border-transparent text-paper hover:text-sea-light`}>
        {label}
      </Link>
    )
  }
  return (
    <NavLink
      to={to}
      onClick={onClick}
      className={({ isActive }) =>
        `${base} ${isActive ? 'border-sea-light text-paper' : 'border-transparent text-paper hover:text-sea-light'}`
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
    <header className="sticky top-0 z-50 bg-black text-paper">
      <Container>
        <nav aria-label="Main" className="flex h-[76px] items-center gap-8">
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
            className="ml-auto inline-flex size-11 items-center justify-center border border-paper/40 text-paper sm:ml-0 xl:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            {open ? <X size={18} /> : <Menu size={18} />}
          </button>
        </nav>

        {open && (
          <div id="mobile-nav" className="flex flex-col gap-2 border-t border-paper/20 py-5 xl:hidden">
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
