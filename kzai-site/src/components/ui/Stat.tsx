import type { ReactNode } from 'react'

type Tone = 'ink' | 'bullish' | 'bearish' | 'warn' | 'signature' | 'dim'

const TONE: Record<Tone, string> = {
  ink: 'text-ink',
  bullish: 'text-bullish',
  bearish: 'text-bearish',
  warn: 'text-warn',
  signature: 'text-signature',
  dim: 'text-ink-soft',
}

/** A headline number with its label and — always — its denominator line. */
export function Stat({
  label,
  value,
  sub,
  tone = 'ink',
  size = 'lg',
  className = '',
}: {
  label: string
  value: ReactNode
  /** The denominator, window or unit the value cannot travel without. */
  sub?: ReactNode
  tone?: Tone
  size?: 'md' | 'lg'
  className?: string
}) {
  return (
    <div className={`panel flex h-full flex-col p-5 ${className}`}>
      <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">{label}</p>
      <p className={`num mt-2 font-bold ${size === 'lg' ? 'text-3xl' : 'text-xl'} ${TONE[tone]}`}>
        {value}
      </p>
      {sub && <p className="num mt-1.5 text-[11px] leading-relaxed text-ink-soft">{sub}</p>}
    </div>
  )
}

/** A label / value row inside a card. */
export function Row({
  label,
  children,
  className = '',
}: {
  label: string
  children: ReactNode
  className?: string
}) {
  return (
    <div
      className={`flex items-baseline justify-between gap-4 border-t border-hair/60 py-2.5 first:border-t-0 ${className}`}
    >
      <span className="num text-[11px] uppercase tracking-wider text-ink-faint">{label}</span>
      <span className="num text-right text-sm font-bold text-ink">{children}</span>
    </div>
  )
}
