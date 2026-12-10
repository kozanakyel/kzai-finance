import type { AnchorHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'

type Variant = 'primary' | 'ghost' | 'light' | 'ghostLight' | 'saffron'

const VARIANTS: Record<Variant, string> = {
  primary: 'border-ink bg-ink text-paper hover:border-sea hover:bg-sea',
  ghost: 'border-ink bg-transparent text-ink hover:bg-ink hover:text-paper',
  /** For dark bands. */
  light: 'border-paper bg-paper text-ink hover:border-sea-light hover:bg-sea-light',
  ghostLight: 'border-paper bg-transparent text-paper hover:bg-paper hover:text-ink',
  /** The one accent on a dark band (the name stays for callers). */
  saffron: 'border-sea-light bg-sea-light text-ink hover:border-paper hover:bg-paper',
}

const BASE =
  'inline-flex min-h-12 items-center gap-2 border px-6 font-sans text-[13px] font-medium uppercase tracking-[0.14em] [font-stretch:75%] transition-colors'

export function LinkButton({
  children,
  variant = 'primary',
  className = '',
  ...rest
}: AnchorHTMLAttributes<HTMLAnchorElement> & {
  children: ReactNode
  variant?: Variant
}) {
  return (
    <a className={`${BASE} ${VARIANTS[variant]} ${className}`} {...rest}>
      {children}
    </a>
  )
}

/** LinkButton for in-app routes: same look, client-side navigation. */
export function RouteButton({
  children,
  to,
  variant = 'primary',
  className = '',
}: {
  children: ReactNode
  to: string
  variant?: Variant
  className?: string
}) {
  return (
    <Link to={to} className={`${BASE} ${VARIANTS[variant]} ${className}`}>
      {children}
    </Link>
  )
}
