import { useState } from 'react'
import { CrowdFlow } from '../diagrams/CrowdFlow'
import { ARCHETYPES, TONE_HEX } from '../../data/personalities'
import type { CrowdDay, CrowdRun, Person } from '../../lib/api'

/** 48 hairline ticks on the outer ring, every sixth one long (a dial of the day). */
const TICKS = Array.from({ length: 48 }, (_, i) => {
  const a = (i / 48) * Math.PI * 2
  const long = i % 6 === 0
  const r1 = 49.2
  const r0 = long ? 46.4 : 47.6
  return { x1: 50 + r0 * Math.cos(a), y1: 50 + r0 * Math.sin(a), x2: 50 + r1 * Math.cos(a), y2: 50 + r1 * Math.sin(a), long }
})

/**
 * The live crowd inside a hairline dial (brand v2, daylight): a slowly turning
 * ring of 48 ticks around the day's square, laid out for a circle. Chips under
 * it bring one temperament forward.
 */
export function KylixCrowd({
  run,
  people,
  day,
  quoted,
}: {
  run?: CrowdRun
  people?: Person[]
  day?: CrowdDay
  quoted: string[]
}) {
  const [focus, setFocus] = useState<string | null>(null)
  const present = ARCHETYPES.filter((a) => !people || people.some((p) => p.archetype === a.id))

  return (
    <figure className="flex flex-col gap-4">
      <div className="relative aspect-square w-full">
        <svg viewBox="0 0 100 100" aria-hidden className="absolute inset-0 size-full">
          <circle cx="50" cy="50" r="49.6" fill="none" stroke="#111111" strokeWidth="0.18" />
          <g className="kz-dial" stroke="#111111" strokeLinecap="square">
            {TICKS.map((t, i) => (
              <line key={i} x1={t.x1} y1={t.y1} x2={t.x2} y2={t.y2} strokeWidth={t.long ? 0.3 : 0.18} />
            ))}
            <circle cx="50" cy="3.2" r="0.9" fill="#23465a" stroke="none" />
          </g>
          <circle cx="50" cy="50" r="45.6" fill="#faf8f3" stroke="#d9d4cb" strokeWidth="0.18" />
        </svg>
        <div className="absolute inset-0 [clip-path:circle(45.3%_at_50%_50%)]">
          <CrowdFlow run={run} people={people} day={day} quoted={quoted} shape="circle" focus={focus} />
        </div>
      </div>

      <div role="group" aria-label="Highlight a temperament" className="flex flex-wrap justify-center gap-2">
        {present.map((a) => {
          const on = focus === a.id
          return (
            <button
              key={a.id}
              type="button"
              aria-pressed={on}
              onClick={() => setFocus(on ? null : a.id)}
              className={`inline-flex min-h-11 items-center gap-2 border border-ink px-4 font-display text-[13px] uppercase tracking-[0.12em] transition-colors ${
                on ? 'bg-ink text-paper' : 'bg-transparent text-ink hover:bg-panel-2'
              }`}
            >
              <span
                aria-hidden
                className="size-3 rounded-full"
                style={{ background: TONE_HEX[a.tone], boxShadow: on ? '0 0 0 1.5px #f4f1ea' : undefined }}
              />
              {a.label}
            </button>
          )
        })}
      </div>

      <figcaption className="num flex flex-wrap justify-center gap-x-4 gap-y-1.5 text-center text-[11.5px] text-ink-dim">
        <span>size = money held</span>
        <span>faded = asleep</span>
        <span>ring = traded</span>
        <span>dashed ring = a reflex they set</span>
        <span>A = round A</span>
        <span>line = post · dashed = message · dotted = group</span>
      </figcaption>
    </figure>
  )
}
