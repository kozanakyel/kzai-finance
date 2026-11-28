import type { AnchorHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'

type Variant = 'primary' | 'ghost' | 'light' | 'ghostLight' | 'saffron'

const VARIANTS: Record<Variant, string> = {
  primary: 'border-ink bg-ink text-paper hover:border-terracotta hover:bg-terracotta',
  ghost: 'border-ink bg-transparent text-ink hover:bg-ink hover:text-paper',
  /** For dark bands. */
  light: 'border-paper bg-paper text-ink hover:border-saffron hover:bg-saffron',
  ghostLight: 'border-paper bg-transparent text-paper hover:bg-paper hover:text-ink',
  saffron: 'border-saffron bg-saffron text-ink hover:border-paper hover:bg-paper',
}

const BASE =
  'inline-flex min-h-12 items-center gap-2 rounded-full border-2 px-6 text-base font-semibold transition-colors'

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
