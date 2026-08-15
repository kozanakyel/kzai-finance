import type { ReactNode } from 'react'

type Tone = 'neutral' | 'accent' | 'signature' | 'bullish' | 'bearish' | 'warn'

const TONES: Record<Tone, string> = {
  neutral: 'border-line bg-panel-2 text-ink-dim',
  accent: 'border-accent/50 bg-transparent text-accent',
  signature: 'border-signature/50 bg-transparent text-signature',
  bullish: 'border-bullish/50 bg-transparent text-bullish',
  bearish: 'border-bearish/50 bg-transparent text-bearish',
  warn: 'border-warn/50 bg-transparent text-warn',
}

export function Badge({
  children,
  tone = 'neutral',
  className = '',
}: {
  children: ReactNode
  tone?: Tone
  className?: string
}) {
  return (
    <span
      className={`num inline-flex items-center gap-1.5 border px-2.5 py-1 text-[11px] font-medium uppercase tracking-wider ${TONES[tone]} ${className}`}
    >
      {children}
    </span>
  )
}
