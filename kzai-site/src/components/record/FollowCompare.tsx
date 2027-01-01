import { LINE, type FollowLines, pctOf } from '../../lib/follow'
import { useCoin } from '../../hooks/useCoin'

function pct(v: number): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`
}

/** The headline: following only the "up" calls against simply holding. */
export function FollowHeadline({ lines, holdPct, className = '' }: { lines: FollowLines; holdPct: number; className?: string }) {
  const coinName = useCoin().name
  const up = pctOf(lines.upOnly.values)
  const gap = up - holdPct
  const ahead = gap >= 0
  const verdict = ahead ? (up < 0 && holdPct < 0 ? 'less lost than holding' : 'ahead of holding') : 'behind holding'
  const points = Math.abs(gap) >= 10 ? Math.round(Math.abs(gap)).toString() : Math.abs(gap).toFixed(1)
  return (
    <div
      className={`flex min-w-0 flex-col justify-center gap-2 rounded-none px-6 py-6 sm:px-7 ${ahead ? 'bg-black text-paper' : 'border border-hair text-ink'} ${className}`}
    >
      <span className="num text-[11.5px] uppercase tracking-[0.08em]">following only the “up” calls</span>
      <span className="display text-[56px] leading-[0.95] sm:text-[72px]" style={ahead ? { color: '#e8a93b' } : undefined}>
        {points} point{points === '1' ? '' : 's'}
      </span>
      <span className="text-[15px] leading-normal">
        {verdict} {coinName} over the same {lines.days + 1} days: {pct(up)} against {pct(holdPct)}.
      </span>
    </div>
  )
}

type Row = { key: string; color: string; name: string; value: number; text: string; days: string }

/** The chart's key: four tidy rows, best first, each with its rule. `crowdColor` is the crowd's line on the chart beside it. */
export function FollowKey({ lines, crowdPct, holdPct, people, crowdColor = LINE.crowd }: { lines: FollowLines; crowdPct: number; holdPct: number; people: number | null; crowdColor?: string }) {
  const coinName = useCoin().name
  const d = lines.days
  const rows: Row[] = [
    {
      key: 'up',
      color: LINE.upOnly,
      name: 'Only the “up” calls',
      value: pctOf(lines.upOnly.values),
      text: 'Buys after an “up” call, holds one day, otherwise waits in cash.',
      days: `${lines.upOnly.daysIn} of ${d} days in ${coinName}`,
    },
    {
      key: 'every',
      color: LINE.every,
      name: 'Follows every call',
      value: pctOf(lines.every.values),
      text: 'Buys on “up”, sells on “down”; on “neutral” keeps yesterday’s position.',
      days: `${lines.every.daysIn} of ${d} days in ${coinName}`,
    },
    {
      key: 'crowd',
      color: crowdColor,
      name: 'The crowd’s own wallets',
      value: crowdPct,
      text: `${people ? `All ${people} people’s` : 'All the people’s'} money, net of deposits. Each person decides; most keep some coins.`,
      days: 'its own decisions',
    },
    { key: 'hold', color: LINE.hold, name: 'Just holding', value: holdPct, text: `Bought ${coinName} on the first day and never sold.`, days: `${d} of ${d} days` },
  ].sort((a, b) => b.value - a.value)
  return (
    <div className="flex min-w-0 flex-col">
      {rows.map((r, i) => (
        <div key={r.key} className={`grid grid-cols-[6px_minmax(0,1fr)_auto] gap-x-3.5 gap-y-1 py-3.5 ${i ? 'border-t border-hair' : ''}`}>
          <span className="row-span-3 rounded-[3px] sm:row-span-2" style={{ backgroundColor: r.color }} aria-hidden />
          <span className="text-[15px] font-semibold text-ink">{r.name}</span>
          <span className="text-right font-display text-2xl font-light leading-none" style={{ color: r.color }}>
            {pct(r.value)}
          </span>
          <span className="col-span-2 text-[13px] leading-snug text-ink-soft sm:col-span-1">{r.text}</span>
          <span className="num col-span-2 col-start-2 self-end text-[11px] text-ink-faint sm:col-span-1 sm:col-start-auto sm:whitespace-nowrap sm:text-right">{r.days}</span>
        </div>
      ))}
    </div>
  )
}

export function FollowNote({ days, live, holdPct, shaded = true }: { days: number; live: number | null; holdPct: number; shaded?: boolean }) {
  const coinName = useCoin().name
  return (
    <p className="num border-t border-hair pt-3 text-[11.5px] leading-relaxed text-ink-faint">
      {days} days{live !== null && live > 0 && live < days ? `, ${days - live} replayed and ${live} live${shaded ? ' (shaded)' : ''}` : ''}.{' '}
      {holdPct < 0
        ? `${coinName} fell over this window, so waiting in cash helped; a rising market has not tested these rules yet.`
        : `${coinName} rose over this window, so days in cash cost money; a falling market has not tested these rules yet.`}{' '}
      The saffron and light-blue lines are hypothetical: close to close, no fees or slippage. Not advice.
    </p>
  )
}
