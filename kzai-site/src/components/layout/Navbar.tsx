import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import './navigation.css'
import { REPOSITORY } from '../../data/publications'
import { NAV, SITE } from '../../data/site'
import { Wordmark } from './Wordmark'
import { CoinMenu } from './CoinMenu'
import { usePopulation } from '../../hooks/usePopulation'

/* The canvas header: black, links either side of the centred lockup, and the arena
   switch (Bitcoin, Ethereum, Starknet). Below xl the links
   fold into a menu; on a phone the switch opens a sheet. Links keep the chosen coin. */

const LEFT = NAV.slice(0, 3)
const RIGHT = NAV.slice(3)

function NavItem({ to: path, label, onClick }: { to: string; label: string; onClick?: () => void }) {
  const { href } = usePopulation()
  const to = path.includes('#') ? path : href(path)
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

function Github() {
  return <a href={REPOSITORY} aria-label="GitHub repository" className="shrink-0 p-1 hover:opacity-80">
    <img src="/brand/github.svg" width="22" height="22" className="invert" alt="" />
  </a>
}

export function Navbar() {
  const [open, setOpen] = useState(false)
  const toggle = useRef<HTMLButtonElement>(null)
  const close = () => setOpen(false)
  // The Kirke page opens on black, so the header runs into it without a line.
  const seamless = useLocation().pathname.replace(/\/$/, '') === '/kirke'
  useEffect(() => {
    if (!open) return
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        close()
        toggle.current?.focus()
      }
    }
    const outside = (event: PointerEvent) => {
      if (!(event.target as Element).closest('#mobile-nav, [aria-controls="mobile-nav"]')) close()
    }
    const wide = matchMedia('(min-width: 80rem)')
    wide.addEventListener('change', close)
    window.addEventListener('keydown', escape)
    window.addEventListener('pointerdown', outside)
    return () => {
      wide.removeEventListener('change', close)
      window.removeEventListener('keydown', escape)
      window.removeEventListener('pointerdown', outside)
    }
  }, [open])

  return (
    <header className={`sticky top-0 z-50 border-b bg-black text-paper ${seamless ? 'border-transparent' : 'border-paper/15'}`}>
      <div className="mx-auto w-full max-w-[1280px] px-5 sm:px-8 lg:px-12">
        <nav aria-label="Main" className="flex h-[82px] items-center gap-2 sm:gap-5 xl:grid xl:grid-cols-[1fr_auto_1fr]">
          <div className="hidden items-center justify-between gap-7 pr-8 xl:flex">
            {LEFT.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} />
            ))}
          </div>

          <Link to="/" onClick={close} aria-label={`${SITE.name} home`} className="xl:justify-self-center">
            <Wordmark />
          </Link>

          <div className="hidden items-center justify-between gap-3 pl-2 xl:flex">
            {RIGHT.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} />
            ))}
            <CoinMenu />
            <Github />
          </div>

          <div className="ml-auto hidden sm:block xl:hidden">
            <CoinMenu />
          </div>
          <div className="ml-auto sm:hidden">
            <CoinMenu compact />
          </div>
          <div className="xl:hidden"><Github /></div>
          <button
            type="button"
            ref={toggle}
            className="nav-toggle inline-flex size-11 items-center justify-center rounded-full hover:bg-white/10 xl:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            <span aria-hidden="true" />
          </button>
        </nav>

        {open && (
          <div id="mobile-nav" className="flex max-h-[calc(100dvh-84px)] flex-col gap-2 overflow-y-auto border-t border-paper/15 py-4 xl:hidden">
            {NAV.map((item) => (
              <NavItem key={item.to} to={item.to} label={item.label} onClick={close} />
            ))}
          </div>
        )}
      </div>
    </header>
  )
}
