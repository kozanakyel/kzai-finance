import type { AnchorHTMLAttributes, ReactNode } from 'react'

type Variant = 'primary' | 'ghost'

const VARIANTS: Record<Variant, string> = {
  primary:
    'border-accent bg-accent text-white hover:bg-accent-soft hover:border-accent-soft',
  ghost: 'border-line bg-transparent text-ink-dim hover:text-ink hover:border-ink-faint',
}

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
    <a
      className={`num inline-flex items-center gap-2 rounded-md border px-4 py-2.5 text-sm font-medium transition-colors ${VARIANTS[variant]} ${className}`}
      {...rest}
    >
      {children}
    </a>
  )
}
