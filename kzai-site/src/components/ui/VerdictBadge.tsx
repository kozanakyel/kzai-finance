import type { Action, TrapSide, Verdict } from '../../lib/api'
import { TRAP_LABEL } from '../../lib/api'
import { Badge } from './Badge'

/** Color never carries the meaning alone: every badge prints its word. */

export function verdictTone(v: Verdict): 'bullish' | 'bearish' | 'neutral' {
  return v === 'bullish' ? 'bullish' : v === 'bearish' ? 'bearish' : 'neutral'
}

export function VerdictBadge({ verdict, className = '' }: { verdict: Verdict; className?: string }) {
  return (
    <Badge tone={verdictTone(verdict)} className={className}>
      {verdict}
    </Badge>
  )
}

export function ActionBadge({ action, fallback = false }: { action: Action; fallback?: boolean }) {
  const tone = action === 'BUY' ? 'bullish' : action === 'SELL' ? 'bearish' : 'neutral'
  return (
    <Badge tone={tone}>
      {action.toLowerCase()}
      {fallback ? ' · fallback' : ''}
    </Badge>
  )
}

export function TrapBadge({ side }: { side: TrapSide }) {
  const tone = side === 'none' ? 'neutral' : 'warn'
  return <Badge tone={tone}>trap · {TRAP_LABEL[side]}</Badge>
}

export function ModeBadge({ mode }: { mode: string }) {
  return <Badge tone={mode === 'live' ? 'bullish' : 'neutral'}>{mode}</Badge>
}
