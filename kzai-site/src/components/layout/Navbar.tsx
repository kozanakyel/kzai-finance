import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { Wordmark } from './Wordmark'

/* The canvas header: black, links either side of the centred lockup, and one
   outlined button in KZAI's light sea. Below xl the links fold into a menu. */

const LEFT = NAV.slice(0, 3)
const RIGHT = NAV.slice(3)

const cta =
  'label-caps inline-flex min-h-11 items-center justify-center whitespace-nowrap border border-sea-light px-4 text-sea-light transition-colors hover:bg-sea-light hover:text-black'

function NavItem({ to, label, onClick }: { to: string; label: string; onClick?: () => void }) {
  const base = 'label-caps border-b py-1.5 transition-colors'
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
      className={({ isActive }) => `${base} ${isActive ? 'border-sea-light text-paper' : 'border-transparent text-paper hover:text-sea-light'}`}
    >
      {label}
    </NavLink>
  )
}

export function Navbar() {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)

  return (
    <header className="sticky top-0 z-50 border-b border-paper/15 bg-black text-paper">
      <div className="mx-auto w-full max-w-[1280px] px-5 sm:px-8 lg:px-12">
        <nav aria-label="Main" className="flex h-[82px] items-center gap-7 xl:grid xl:grid-cols-[1fr_auto_1fr]">
          <div className="hidden items-center justify-between gap-7 pr-8 xl:flex">
            {LEFT.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} />
            ))}
          </div>

          <Link to="/" onClick={close} aria-label={`${SITE.name} home`} className="xl:justify-self-center">
            <Wordmark />
          </Link>

          <div className="hidden items-center justify-between gap-6 pl-8 xl:flex">
            {RIGHT.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} />
            ))}
            <Link to="/today" className={cta}>
              Today’s run
            </Link>
          </div>

          <Link to="/today" className={`${cta} ml-auto hidden sm:inline-flex xl:hidden`}>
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
            <Link to="/today" onClick={close} className={`${cta} mt-3 sm:hidden`}>
              Today’s run
            </Link>
          </div>
        )}
      </div>
    </header>
  )
}
