import { useState } from 'react'
import { CrowdFlow } from '../diagrams/CrowdFlow'
import { ARCHETYPES, TONE_HEX } from '../../data/personalities'
import type { CrowdDay, CrowdRun, Person } from '../../lib/api'

const RING_DOTS = Array.from({ length: 48 }, (_, i) => {
  const a = (i / 48) * Math.PI * 2
  return { left: 50 + 47.7 * Math.cos(a), top: 50 + 47.7 * Math.sin(a) }
})

/**
 * The live crowd inside a terracotta kylix tondo: a ring of 48 dots around
 * the day's square, laid out for a circle. Chips under it bring one
 * temperament forward.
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
      <div className="relative aspect-square w-full rounded-full bg-terracotta">
        {RING_DOTS.map((d, i) => (
          <span
            key={i}
            aria-hidden
            className="absolute size-[1.25%] -translate-x-1/2 -translate-y-1/2 rounded-full bg-bone"
            style={{ left: `${d.left}%`, top: `${d.top}%` }}
          />
        ))}
        <div className="absolute inset-[4.6%] rounded-full bg-panel" />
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
              className={`inline-flex min-h-11 items-center gap-2 rounded-full border-2 border-ink px-4 text-sm font-medium transition-colors ${
                on ? 'bg-ink text-paper' : 'bg-transparent text-ink hover:bg-panel-2'
              }`}
            >
              <span
                aria-hidden
                className="size-3 rounded-full"
                style={{ background: TONE_HEX[a.tone], boxShadow: on ? '0 0 0 1.5px #f2e9d8' : undefined }}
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
