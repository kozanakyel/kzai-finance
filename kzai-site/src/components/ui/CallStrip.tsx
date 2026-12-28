import type { CrowdScorecard, ScoredDay } from '../../lib/api'

/** Sea for a call the next close agreed with, deep terracotta for one it did not. */
export const RIGHT = '#4f8aa8'
export const WRONG = '#b8471f'

function signed(v: number): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`
}

function callLabel(d: ScoredDay): string {
  const said = d.verdict === 'bullish' ? 'said up' : 'said down'
  return `${d.date}: ${said}, next close ${signed(d.next_move_pct)}, ${d.hit ? 'right' : 'wrong'}`
}

/** One square per day the crowd picked a side, oldest first: sea right,
 *  deep terracotta wrong, ▲ said up, ▼ said down. Neutral days are not calls. */
export function CallStrip({ days, size = 14 }: { days: ScoredDay[]; size?: number }) {
  const calls = days.filter((d) => d.verdict !== 'neutral')
  return (
    <span className="flex flex-wrap gap-1" role="img" aria-label={`${calls.length} calls, oldest first: ${calls.filter((d) => d.hit).length} right`}>
      {calls.map((d) => (
        <span
          key={d.date}
          title={callLabel(d)}
          className="inline-flex items-center justify-center rounded-[4px] leading-none text-white"
          style={{ width: size, height: size, fontSize: Math.round(size * 0.6), backgroundColor: d.hit ? RIGHT : WRONG }}
        >
          {d.verdict === 'bullish' ? '▲' : '▼'}
        </span>
      ))}
    </span>
  )
}

export function CallLegend({ dark = false }: { dark?: boolean }) {
  return (
    <span className={`num flex flex-wrap gap-x-3.5 gap-y-1.5 text-[11px] ${dark ? 'text-paper-dim' : 'text-ink-faint'}`}>
      <span className="inline-flex items-center gap-1.5">
        <span className="size-[11px] rounded-[3px]" style={{ backgroundColor: RIGHT }} />
        right
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span className="size-[11px] rounded-[3px]" style={{ backgroundColor: WRONG }} />
        wrong
      </span>
      <span>▲ said up · ▼ said down</span>
    </span>
  )
}

/** One bar cut into shares. It keeps its size however many days it counts. */
export function ShareBar({ label, parts }: { label: string; parts: { n: number; color: string }[] }) {
  return (
    <span className="flex h-2.5 gap-0.5" role="img" aria-label={label}>
      {parts.filter((p) => p.n > 0).map((p) => (
        <span key={p.color} style={{ flex: p.n, backgroundColor: p.color }} />
      ))}
    </span>
  )
}

/** Pick one crowd's card out of the scorecard, or null. */
export function cardFor(crowds: CrowdScorecard[] | undefined, population: string | null | undefined): CrowdScorecard | null {
  if (!crowds || !population) return null
  return crowds.find((c) => c.population_id === population) ?? null
}
