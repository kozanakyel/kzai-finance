import { LINE, type FollowLines, pctOf } from '../../lib/follow'
import { useCoin } from '../../hooks/useCoin'

const MONO = 'IBM Plex Mono, monospace'

function pct(v: number): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`
}
function pct1(v: number): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)}%`
}
function dayLabel(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short' })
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

/** Four lines in percent from the same starting money, live days shaded,
 *  value pills at the end kept apart so they never overlap. */
export function FollowChart({
  dates,
  hold,
  crowd,
  lines,
  crowdPct,
  holdPct,
  firstLive,
}: {
  dates: string[]
  hold: number[]
  crowd: number[]
  lines: FollowLines
  crowdPct: number
  holdPct: number
  /** Index of the first live day, when the window ends in a live stretch. */
  firstLive: number | null
}) {
  const n = dates.length
  const asPct = (vs: number[]) => vs.map((v) => (vs[0] ? (v / vs[0] - 1) * 100 : 0))
  const series = [
    { key: 'hold', color: LINE.hold, width: 2.5, values: asPct(hold), end: holdPct },
    { key: 'every', color: LINE.every, width: 3, values: asPct(lines.every.values), end: pctOf(lines.every.values) },
    { key: 'crowd', color: LINE.crowd, width: 3, values: asPct(crowd), end: crowdPct },
    { key: 'up', color: LINE.upOnly, width: 4, values: asPct(lines.upOnly.values), end: pctOf(lines.upOnly.values) },
  ]
  const W = 760
  const H = 330
  const all = series.flatMap((s) => s.values)
  const lo = Math.min(...all, 0)
  const hi = Math.max(...all, 0) + 0.5
  const L = 50
  const R = 92
  const x = (i: number) => L + ((W - L - R) * i) / Math.max(1, n - 1)
  const y = (v: number) => 14 + ((H - 44) * (hi - v)) / (hi - lo || 1)
  const pts = (vs: number[]) => vs.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`)
  const step = hi - lo > 24 ? 10 : 5
  const ticks: number[] = []
  for (let t = 0; t >= lo; t -= step) ticks.push(t)
  for (let t = step; t <= hi; t += step) ticks.push(t)
  const gapDays = Math.max(1, Math.round((n - 1) / 4))
  const xTicks = Array.from({ length: n }, (_, i) => i).filter((i) => (i % gapDays === 0 && n - 1 - i > gapDays / 2) || i === n - 1)
  const ends = series.map((s) => ({ ...s, y: y(s.values[n - 1]) })).sort((a, b) => a.y - b.y)
  for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 30)
  const liveX = firstLive !== null && firstLive > 0 ? (x(firstLive - 1) + x(firstLive)) / 2 : null
  const up = series[3]
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full"
      role="img"
      aria-label={`Four lines over ${n} days from the same starting money, ending at: only the up calls ${pct1(up.end)}, follows every call ${pct1(series[1].end)}, the crowd ${pct1(crowdPct)}, holding ${pct1(holdPct)}.`}
    >
      {liveX !== null && (
        <g>
          <rect x={liveX} y={14} width={x(n - 1) - liveX} height={H - 44} fill="#f2e9d8" opacity={0.75} />
          <text x={liveX + 5} y={26} fontSize={10} fontWeight={600} fill="#55504a" fontFamily={MONO}>
            LIVE
          </text>
        </g>
      )}
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="#d8cdb8" />
          <text x={L - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill="#55504a" fontFamily={MONO}>
            {t === 0 ? '0%' : `${t > 0 ? '+' : '−'}${Math.abs(t)}%`}
          </text>
        </g>
      ))}
      {xTicks.map((i) => (
        <text key={i} x={x(i)} y={H - 6} textAnchor="middle" fontSize={11} fill="#55504a" fontFamily={MONO}>
          {dayLabel(dates[i])}
        </text>
      ))}
      <polygon points={[...pts(up.values), ...pts(series[0].values).reverse()].join(' ')} fill={LINE.upOnly} opacity={0.1} />
      {series.map((s) => (
        <polyline key={s.key} points={pts(s.values).join(' ')} fill="none" stroke={s.color} strokeWidth={s.width} strokeLinejoin="round" strokeLinecap="round" />
      ))}
      {series.map((s) => (
        <circle key={s.key} cx={x(n - 1)} cy={y(s.values[n - 1])} r={5} fill={s.color} />
      ))}
      {ends.map((s) => (
        <g key={s.key}>
          <rect x={x(n - 1) + 10} y={s.y - 13} width={76} height={26} rx={13} fill={s.color} />
          <text x={x(n - 1) + 48} y={s.y + 5} textAnchor="middle" fontSize={13.5} fontWeight={600} fill="#fff" fontFamily={MONO}>
            {pct1(s.end)}
          </text>
        </g>
      ))}
    </svg>
  )
}
