import type { AnchorHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'

type Variant = 'primary' | 'ghost'

const VARIANTS: Record<Variant, string> = {
  primary:
    'border-signature bg-signature text-on-signature hover:bg-signature-soft hover:border-signature-soft',
  ghost: 'border-line bg-transparent text-ink-dim hover:text-ink hover:border-ink-faint',
}

const BASE =
  'num inline-flex items-center gap-2 rounded-md border px-4 py-2.5 text-sm font-medium transition-colors'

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
