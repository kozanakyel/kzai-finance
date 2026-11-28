import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { pctSigned, usd } from '../../lib/format'

/**
 * The record's main chart: the crowd's equity against holding the coin,
 * one point per stored day. Replayed days are shaded when the page knows
 * where they end; hovering (or arrowing) a day shows that day's numbers.
 * Like every chart on the site it has a table view.
 */

const W = 720
const H = 330
const PAD = { l: 64, r: 78, t: 30, b: 40 }
const MONO = 'IBM Plex Mono, monospace'

export function shortDate(iso: string, weekday = true): string {
  const d = new Date(`${iso}T00:00:00Z`)
  return d.toLocaleDateString('en-GB', {
    timeZone: 'UTC',
    day: 'numeric',
    month: 'short',
    ...(weekday ? { weekday: 'short' as const } : {}),
  })
}

function millions(v: number): string {
  return `$${(v / 1e6).toFixed(Math.abs(v) >= 1e7 ? 1 : 2)}M`
}

export function EquityChart({
  dates,
  crowd,
  hold,
  closes,
  start,
  modes,
  deposits = 0,
  followers = [],
}: {
  dates: string[]
  crowd: number[]
  hold: number[]
  closes: (number | null)[]
  /** The starting equity both lines are measured from. */
  start: number
  /** How each day was run ('replay' or 'live'), null where the page does not know. */
  modes: (string | null)[]
  /** New cash added over the window: in the crowd line, never in its P&L. */
  deposits?: number
  /** Hypothetical lines on the same money as the hold line, drawn solid. */
  followers?: { key: string; label: string; color: string; values: number[] }[]
}) {
  const [table, setTable] = useState(false)
  const n = dates.length
  const [idx, setIdx] = useState<number | null>(null)
  const at = idx ?? n - 1
  const svgRef = useRef<SVGSVGElement>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const tableId = useId()

  // On a phone the chart scrolls sideways; open it on the latest days.
  useEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollLeft = el.scrollWidth
  }, [table, n])

  if (n === 0) {
    return <p className="num text-sm text-ink-faint">no stored days to draw</p>
  }

  const all = [...crowd, ...hold, ...followers.flatMap((f) => f.values)]
  let lo = Math.min(...all)
  let hi = Math.max(...all)
  const pad = (hi - lo) * 0.08 || Math.abs(hi) * 0.01 || 1
  lo -= pad
  hi += pad
  const plotW = W - PAD.l - PAD.r
  const plotH = H - PAD.t - PAD.b
  const x = (i: number) => PAD.l + (n === 1 ? plotW / 2 : (plotW * i) / (n - 1))
  const y = (v: number) => PAD.t + plotH - ((v - lo) / (hi - lo)) * plotH
  const yTicks = [0, 1, 2, 3, 4].map((i) => lo + ((hi - lo) * i) / 4)
  const step = Math.max(1, Math.round((n - 1) / 5))
  const xTicks = Array.from({ length: n }, (_, i) => i).filter((i) => i % step === 0)

  const cp = crowd.map((v, i) => `${x(i)},${y(v)}`)
  const hp = hold.map((v, i) => `${x(i)},${y(v)}`)
  const gap = [...cp, ...hp.slice().reverse()].join(' ')
  // Shade the replayed stretch only when it is one block followed by live days.
  const firstLive = modes.indexOf('live')
  const replayUntil =
    firstLive > 0 && modes.slice(0, firstLive).every((m) => m === 'replay') && modes.slice(firstLive).every((m) => m === 'live')
      ? firstLive
      : null
  const split = replayUntil !== null ? (x(replayUntil - 1) + x(replayUntil)) / 2 : null

  const endLabels = [
    { key: 'crowd', text: 'crowd', color: '#a8441f', y: y(crowd[n - 1]) },
    { key: 'hold', text: 'hold', color: '#17120e', y: y(hold[n - 1]) },
    ...followers.map((f) => ({ key: f.key, text: f.key === 'up' ? 'up only' : 'every call', color: f.color, y: y(f.values[n - 1]) })),
  ].sort((a, b) => a.y - b.y)
  for (let i = 1; i < endLabels.length; i++) endLabels[i].y = Math.max(endLabels[i].y, endLabels[i - 1].y + 14)

  const mode = (i: number) => modes[i] ?? null
  const change = (v: number) => pctSigned(((v - start) / start) * 100)

  const pick = (e: PointerEvent<SVGSVGElement>) => {
    const r = svgRef.current?.getBoundingClientRect()
    if (!r || r.width === 0) return
    const sx = ((e.clientX - r.left) / r.width) * W
    const i = Math.round(((sx - PAD.l) / plotW) * (n - 1))
    setIdx(Math.min(n - 1, Math.max(0, i)))
  }
  const key = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key === 'ArrowLeft') setIdx(Math.max(0, at - 1))
    else if (e.key === 'ArrowRight') setIdx(Math.min(n - 1, at + 1))
    else return
    e.preventDefault()
  }

  return (
    <figure className="flex min-w-0 flex-col gap-3 rounded-[16px] border-[1.5px] border-line bg-panel p-4 sm:p-5">
      <figcaption className="flex flex-wrap items-center justify-between gap-3">
        <p aria-live="polite" className="num flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[13px] text-ink">
          <b className="text-sm">{shortDate(dates[at])}</b>
          {mode(at) && <span className="text-ink-faint">{mode(at)}</span>}
          <span>
            <span className="font-semibold text-signature">crowd</span> {millions(crowd[at])}
          </span>
          <span>
            <b>hold</b> {millions(hold[at])} ({change(hold[at])})
          </span>
          {followers.map((f) => (
            <span key={f.key}>
              <b style={{ color: f.color }}>{f.label}</b> {millions(f.values[at])} ({change(f.values[at])})
            </span>
          ))}
          {closes[at] !== null && closes[at] !== undefined && <span className="text-ink-faint">close {usd(closes[at])}</span>}
        </p>
        <button
          type="button"
          onClick={() => setTable((v) => !v)}
          aria-expanded={table}
          aria-controls={tableId}
          className="num min-h-9 rounded-full border border-line px-3 text-[10px] uppercase tracking-wider text-ink-dim transition-colors hover:border-ink hover:text-ink"
        >
          {table ? 'chart view' : 'table view'}
        </button>
      </figcaption>

      {!table && (
        <div ref={scrollRef} className="overflow-x-auto">
          <svg
            ref={svgRef}
            viewBox={`0 0 ${W} ${H}`}
            className="h-auto w-full min-w-[540px] cursor-crosshair touch-pan-y outline-none focus-visible:ring-2 focus-visible:ring-sea"
            role="img"
            aria-label={`Line chart of the crowd's equity against holding, ${n} stored days. The crowd ends at ${millions(crowd[n - 1])}, holding at ${millions(hold[n - 1])}. Use the arrow keys to step through days.`}
            tabIndex={0}
            onPointerMove={pick}
            onPointerDown={pick}
            onKeyDown={key}
          >
            {split !== null && (
              <g>
                <rect x={PAD.l} y={PAD.t} width={split - PAD.l} height={plotH} fill="#e9dfcb" opacity={0.6} />
                <text x={PAD.l + 8} y={PAD.t - 10} fill="#6b5f53" fontSize={10} fontFamily={MONO} letterSpacing="0.06em">
                  REPLAYED · {replayUntil} {replayUntil === 1 ? 'DAY' : 'DAYS'}
                </text>
                <line x1={split} x2={split} y1={PAD.t} y2={PAD.t + plotH} stroke="#23465a" strokeWidth={1.5} strokeDasharray="4 4" />
                <text x={split + 5} y={PAD.t - 10} fill="#23465a" fontSize={10} fontWeight={600} fontFamily={MONO}>
                  LIVE
                </text>
              </g>
            )}
            {yTicks.map((t) => (
              <g key={t}>
                <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} stroke="#d8cdb8" />
                <text x={PAD.l - 8} y={y(t) + 3.5} fill="#6b5f53" fontSize={10} textAnchor="end" fontFamily={MONO}>
                  {millions(t)}
                </text>
              </g>
            ))}
            {xTicks.map((i) => (
              <text key={i} x={x(i)} y={H - PAD.b + 20} fill="#6b5f53" fontSize={10} textAnchor="middle" fontFamily={MONO}>
                {shortDate(dates[i], false)}
              </text>
            ))}
            <polygon points={gap} fill="#c2552b" opacity={0.13} />
            <polyline points={hp.join(' ')} fill="none" stroke="#17120e" strokeWidth={2} strokeLinejoin="round" />
            {followers.map((f) => (
              <polyline
                key={f.key}
                points={f.values.map((v, i) => `${x(i)},${y(v)}`).join(' ')}
                fill="none"
                stroke={f.color}
                strokeWidth={f.key === 'up' ? 3.25 : 2.5}
                strokeLinejoin="round"
              />
            ))}
            <polyline points={cp.join(' ')} fill="none" stroke="#c2552b" strokeWidth={2.75} strokeLinejoin="round" />
            <line x1={x(at)} x2={x(at)} y1={PAD.t} y2={PAD.t + plotH} stroke="#17120e" strokeOpacity={0.45} />
            <circle cx={x(at)} cy={y(crowd[at])} r={4.5} fill="#c2552b" stroke="#f7f0e2" strokeWidth={1.5} />
            <circle cx={x(at)} cy={y(hold[at])} r={4.5} fill="#17120e" stroke="#f7f0e2" strokeWidth={1.5} />
            {followers.map((f) => (
              <circle key={f.key} cx={x(at)} cy={y(f.values[at])} r={4.5} fill={f.color} stroke="#f7f0e2" strokeWidth={1.5} />
            ))}
            {endLabels.map((l) => (
              <text key={l.key} x={x(n - 1) + 8} y={l.y + 4} fill={l.color} fontSize={11.5} fontWeight={600}>
                {l.text}
              </text>
            ))}
          </svg>
        </div>
      )}

      {table && (
        <div id={tableId} className="max-h-[420px] overflow-auto">
          <table className="w-full min-w-[480px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-ink-faint">
                {['date', 'run', 'crowd', 'hold', ...followers.map((f) => f.label), 'close'].map((h, i) => (
                  <th key={h} className={`num px-3 py-2 text-[10px] font-medium uppercase tracking-wider ${i > 1 ? 'text-right' : ''}`}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dates.map((d, i) => (
                <tr key={d} className="border-b border-line/50 last:border-0">
                  <td className="num px-3 py-2 text-ink">{d}</td>
                  <td className="num px-3 py-2 text-ink-dim">{mode(i) ?? 'n/a'}</td>
                  <td className="num px-3 py-2 text-right text-ink">{usd(crowd[i])}</td>
                  <td className="num px-3 py-2 text-right text-ink-dim">{usd(hold[i])}</td>
                  {followers.map((f) => (
                    <td key={f.key} className="num px-3 py-2 text-right text-ink-dim">
                      {usd(f.values[i])}
                    </td>
                  ))}
                  <td className="num px-3 py-2 text-right text-ink-dim">{closes[i] === null ? 'n/a' : usd(closes[i])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="text-[13px] leading-relaxed text-ink-faint">
        Both lines start at {usd(start)}. The hold line is the close, scaled to the crowd’s starting money, so it is also
        the price chart. Shaded between them: the gap.
        {followers.length > 0 && ' The green and blue lines start from the same money and only act on the crowd’s daily call; they are explained below the chart.'}
        {deposits > 0 && ` The crowd line includes ${usd(deposits)} of new cash; the P&L above is net of it.`}
      </p>
    </figure>
  )
}

/** A small line of the market-maker book and its fees, no axes. */
export function BookSpark({ equity, fees }: { equity: number[]; fees: number[] }) {
  const w = 360
  const h = 110
  const all = [0, ...equity, ...fees]
  const lo = Math.min(...all)
  const hi = Math.max(...all)
  const span = hi - lo || 1
  const x = (i: number) => 6 + ((w - 12) * i) / Math.max(1, equity.length - 1)
  const y = (v: number) => 6 + (h - 12) * ((hi - v) / span)
  const line = (vs: number[]) => vs.map((v, i) => `${x(i)},${y(v)}`).join(' ')
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-auto w-full" aria-hidden>
      <line x1={6} x2={w - 6} y1={y(0)} y2={y(0)} stroke="#d8cdb8" />
      <polyline points={line(fees)} fill="none" stroke="#6b5f53" strokeWidth={1.6} strokeDasharray="3 3" />
      <polyline points={line(equity)} fill="none" stroke="#23465a" strokeWidth={2.4} />
    </svg>
  )
}
