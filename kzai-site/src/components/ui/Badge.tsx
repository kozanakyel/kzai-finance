import type { ReactNode } from 'react'

type Tone = 'neutral' | 'accent' | 'signature' | 'bullish' | 'bearish' | 'warn'

/** Pills. Colour never carries the meaning alone: every badge prints its word. */
const TONES: Record<Tone, string> = {
  neutral: 'border-ink/70 bg-transparent text-ink',
  accent: 'border-sea bg-transparent text-sea',
  signature: 'border-terracotta-deep bg-transparent text-terracotta-deep',
  bullish: 'border-sea bg-transparent text-sea',
  bearish: 'border-terracotta-deep bg-transparent text-terracotta-deep',
  warn: 'border-warn bg-transparent text-warn',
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
      className={`num inline-flex items-center gap-1.5 rounded-full border-[1.5px] px-3 py-1 text-[11px] font-medium uppercase tracking-wider ${TONES[tone]} ${className}`}
    >
      {children}
    </span>
  )
}
