import { LINE, type FollowLines, pctOf } from '../../lib/follow'

function pct(v: number): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`
}

type Row = { color: string; name: string; value: number; text: string }

/** The four ways through the same days, ranked, with the gap that matters
 *  most called out: following only the "up" calls against simply holding. */
export function FollowCompare({
  lines,
  crowdPct,
  holdPct,
  replayed,
  startLabel,
}: {
  lines: FollowLines
  crowdPct: number
  holdPct: number
  /** Replayed days in the window, when known; the rest were live. */
  replayed: number | null
  startLabel: string
}) {
  const up = pctOf(lines.upOnly.values)
  const every = pctOf(lines.every.values)
  const n = lines.days
  const rows: Row[] = [
    {
      color: LINE.upOnly,
      name: 'Only the “up” calls',
      value: up,
      text: `Buys after an “up” call and holds for one day. Any other day it waits in cash. In Bitcoin ${lines.upOnly.daysIn} of ${n} days.`,
    },
    {
      color: LINE.every,
      name: 'Follows every call',
      value: every,
      text: `Buys on “up”, sells on “down”. On “neutral” it keeps yesterday’s position: still holding if it held, still in cash if it had sold. In Bitcoin ${lines.every.daysIn} of ${n} days.`,
    },
    {
      color: LINE.crowd,
      name: 'The crowd’s own wallets',
      value: crowdPct,
      text: 'All the people’s money together, net of deposits. Not a rule: each person decides, and most always keep some coins.',
    },
    { color: LINE.hold, name: 'Just holding', value: holdPct, text: `Bought Bitcoin on ${startLabel} and never sold.` },
  ].sort((a, b) => b.value - a.value)
  const scale = Math.max(...rows.map((r) => Math.abs(r.value)), 0.01)
  const gap = up - holdPct
  const ahead = gap >= 0
  const verdict = ahead ? (up < 0 && holdPct < 0 ? 'less lost than holding' : 'ahead of holding') : 'behind holding'
  const points = Math.abs(gap) >= 10 ? Math.round(Math.abs(gap)).toString() : Math.abs(gap).toFixed(1)
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-stretch gap-4">
        <div
          className={`flex min-w-0 flex-[1_1_240px] flex-col justify-center gap-1.5 rounded-2xl px-5 py-[18px] ${ahead ? 'text-white' : 'border-[1.5px] border-line bg-panel text-ink'}`}
          style={ahead ? { backgroundColor: LINE.upOnly } : undefined}
        >
          <span className="num text-[11px] uppercase tracking-[0.08em]">following only the “up” calls</span>
          <span className="font-display text-[40px] font-semibold leading-none sm:text-[44px]">
            {points} point{points === '1' ? '' : 's'}
          </span>
          <span className="text-sm leading-normal">
            {verdict}: {pct(up)} against {pct(holdPct)}.
          </span>
        </div>
        <div className="flex min-w-0 flex-[2_1_320px] flex-col gap-3.5">
          {rows.map((r) => (
            <div key={r.name} className="flex flex-col gap-[5px]">
              <div className="flex items-baseline justify-between gap-2.5">
                <span className="text-sm font-semibold text-ink">{r.name}</span>
                <span className="font-display text-[22px] font-semibold" style={{ color: r.color }}>
                  {pct(r.value)}
                </span>
              </div>
              <div className="h-3.5 overflow-hidden rounded-full bg-bone" aria-hidden>
                <div className="h-full rounded-full" style={{ width: `${(Math.abs(r.value) / scale) * 100}%`, backgroundColor: r.color }} />
              </div>
              <span className="text-[12.5px] leading-snug text-ink-dim">{r.text}</span>
            </div>
          ))}
        </div>
      </div>
      <p className="num border-t border-line pt-3 text-[11.5px] leading-relaxed text-ink-faint">
        {n + 1} days{replayed !== null && replayed > 0 ? `, ${replayed} replayed and ${n + 1 - replayed} live` : ''}.
        {holdPct < 0
          ? ' Bitcoin fell over this window, so waiting in cash helped; a rising market has not tested these rules yet.'
          : ' Bitcoin rose over this window, so days in cash cost money; a falling market has not tested these rules yet.'}{' '}
        The green and blue
        lines are hypothetical: close to close, no fees or slippage. Not advice.
      </p>
    </div>
  )
}
