import type { ReactNode } from 'react'

type Tone = 'neutral' | 'accent' | 'signature' | 'bullish' | 'bearish' | 'warn'

const TONES: Record<Tone, string> = {
  neutral: 'border-line bg-panel-2 text-ink-dim',
  accent: 'border-accent/40 bg-accent/10 text-accent-soft',
  signature: 'border-signature/40 bg-signature/10 text-signature',
  bullish: 'border-bullish/40 bg-bullish/10 text-bullish',
  bearish: 'border-bearish/40 bg-bearish/10 text-bearish',
  warn: 'border-warn/40 bg-warn/10 text-warn',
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
      className={`num inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium uppercase tracking-wider ${TONES[tone]} ${className}`}
    >
      {children}
    </span>
  )
}
