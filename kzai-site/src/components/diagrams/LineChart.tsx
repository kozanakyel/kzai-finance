import { useId, useState } from 'react'

/**
 * A small inline-SVG line chart in the house style, with the table view
 * every chart on the site must offer. No chart library: the site has none
 * and does not need one. All series share one axis; the caller guarantees
 * they share a unit.
 */

export type Series = {
  id: string
  label: string
  color: string
  values: (number | null)[]
}

const W = 720
const H = 300
const PAD = { l: 78, r: 18, t: 18, b: 40 }
const MONO = 'JetBrains Mono, monospace'

function ticks(min: number, max: number, n = 4): number[] {
  if (min === max) {
    const pad = Math.abs(min) * 0.01 || 1
    min -= pad
    max += pad
  }
  const out: number[] = []
  for (let i = 0; i <= n; i += 1) out.push(min + ((max - min) * i) / n)
  return out
}

export function LineChart({
  title,
  dates,
  series,
  format,
  ariaLabel,
}: {
  title: string
  dates: string[]
  series: Series[]
  /** Formats a value for the axis and the table. */
  format: (v: number) => string
  ariaLabel: string
}) {
  const [table, setTable] = useState(false)
  const tableId = useId()

  const all = series.flatMap((s) => s.values).filter((v): v is number => v !== null && !Number.isNaN(v))
  const hasData = dates.length > 0 && all.length > 0
  let yMin = hasData ? Math.min(...all) : 0
  let yMax = hasData ? Math.max(...all) : 1
  if (yMin === yMax) {
    const pad = Math.abs(yMin) * 0.01 || 1
    yMin -= pad
    yMax += pad
  } else {
    const pad = (yMax - yMin) * 0.08
    yMin -= pad
    yMax += pad
  }

  const plotW = W - PAD.l - PAD.r
  const plotH = H - PAD.t - PAD.b
  const x = (i: number) => PAD.l + (dates.length === 1 ? plotW / 2 : (plotW * i) / (dates.length - 1))
  const y = (v: number) => PAD.t + plotH - ((v - yMin) / (yMax - yMin)) * plotH

  const yTicks = ticks(yMin, yMax)
  const xTickIdx = Array.from(new Set([0, Math.floor((dates.length - 1) / 2), dates.length - 1])).filter(
    (i) => i >= 0 && i < dates.length,
  )

  return (
    <figure className="panel min-w-0 p-4 sm:p-6">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-3">
        <span className="num text-xs uppercase tracking-[0.16em] text-ink-faint">{title}</span>
        <button
          type="button"
          onClick={() => setTable((v) => !v)}
          aria-expanded={table}
          aria-controls={tableId}
          className="num border border-line px-3 py-1.5 text-[10px] uppercase tracking-wider text-ink-dim transition-colors hover:border-ink hover:text-ink"
        >
          {table ? 'chart view' : 'table view'}
        </button>
      </figcaption>

      {!table && (
        <div className="mt-4 overflow-x-auto">
          <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[520px]" role="img" aria-label={ariaLabel}>
            {yTicks.map((t) => (
              <g key={t}>
                <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} stroke="#e0ddd4" />
                <text x={PAD.l - 8} y={y(t) + 3.5} fill="#8a887f" fontSize={10} textAnchor="end" fontFamily={MONO}>
                  {format(t)}
                </text>
              </g>
            ))}
            {xTickIdx.map((i) => (
              <text
                key={i}
                x={x(i)}
                y={H - PAD.b + 22}
                fill="#8a887f"
                fontSize={10}
                textAnchor={i === 0 ? 'start' : i === dates.length - 1 ? 'end' : 'middle'}
                fontFamily={MONO}
              >
                {dates[i]}
              </text>
            ))}
            <line x1={PAD.l} x2={W - PAD.r} y1={PAD.t + plotH} y2={PAD.t + plotH} stroke="#cfccc2" />

            {hasData ? (
              series.map((s) => {
                const pts = s.values
                  .map((v, i) => (v === null ? null : `${x(i)},${y(v)}`))
                  .filter((p): p is string => p !== null)
                return (
                  <g key={s.id}>
                    <polyline points={pts.join(' ')} fill="none" stroke={s.color} strokeWidth={2.2} strokeLinejoin="round" strokeLinecap="round" />
                    {dates.length <= 60 &&
                      s.values.map((v, i) =>
                        v === null ? null : <circle key={i} cx={x(i)} cy={y(v)} r={3} fill="#faf9f4" stroke={s.color} strokeWidth={1.8} />,
                      )}
                  </g>
                )
              })
            ) : (
              <text x={W / 2} y={H / 2} fill="#8a887f" fontSize={12} textAnchor="middle" fontFamily={MONO}>
                no stored days to draw
              </text>
            )}
          </svg>
        </div>
      )}

      <div className="num mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-ink-dim">
        {series.map((s) => (
          <span key={s.id} className="inline-flex items-center gap-2">
            <span className="inline-block h-0.5 w-5" style={{ backgroundColor: s.color }} aria-hidden />
            {s.label}
          </span>
        ))}
      </div>

      {table && (
        <div id={tableId} className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[420px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-ink-faint">
                <th className="num px-3 py-2 text-[10px] font-medium uppercase tracking-wider">date</th>
                {series.map((s) => (
                  <th key={s.id} className="num px-3 py-2 text-right text-[10px] font-medium uppercase tracking-wider">
                    {s.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dates.map((d, i) => (
                <tr key={d} className="border-b border-line/50 last:border-0">
                  <td className="num px-3 py-2 text-ink">{d}</td>
                  {series.map((s) => (
                    <td key={s.id} className="num px-3 py-2 text-right text-ink-dim">
                      {s.values[i] === null || s.values[i] === undefined ? 'n/a' : format(s.values[i] as number)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </figure>
  )
}
