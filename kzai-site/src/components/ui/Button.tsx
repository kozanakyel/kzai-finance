import type { AnchorHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'

type Variant = 'primary' | 'ghost'

const VARIANTS: Record<Variant, string> = {
  primary:
    'border-ink bg-ink text-paper hover:bg-signature hover:border-signature hover:text-on-signature',
  ghost: 'border-[#cfccc2] bg-transparent text-ink-dim hover:text-ink hover:border-ink',
}

const BASE =
  'num inline-flex items-center gap-2 border px-5 py-3.5 text-[11px] font-medium uppercase tracking-[0.14em] transition-colors'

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
