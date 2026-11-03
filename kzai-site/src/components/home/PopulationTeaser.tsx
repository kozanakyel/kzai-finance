import { ArrowRight } from 'lucide-react'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { ErrorNote } from '../ui/DataState'
import { Reveal } from '../ui/Reveal'
import { ARCHETYPES, TONE_HEX, TONE_INK } from '../../data/personalities'
import type { ApiState } from '../../hooks/useApi'
import type { People } from '../../lib/api'

export function PopulationTeaser({ people }: { people: ApiState<People> }) {
  const rows = people.status === 'ok' ? people.data.people : null
  const title = rows ? `${rows.length} people this voyage.` : 'The people this voyage.'
  const present = ARCHETYPES.filter((a) => !rows || rows.some((p) => p.archetype === a.id))

  return (
    <Section
      eyebrow="The population"
      title={title}
      lede="Each one keeps a diary. Head counts come from /crowd/people, never from the copy."
    >
      {people.status === 'error' && (
        <ErrorNote what="the head counts" detail={people.detail} httpStatus={people.httpStatus} className="mb-6" />
      )}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {present.map((a, i) => {
          const n = rows ? rows.filter((p) => p.archetype === a.id).length : null
          return (
            <Reveal key={a.id} delay={i * 0.04} className="h-full">
              <li className="panel flex h-full flex-col items-center gap-3 p-6 text-center">
                <span
                  aria-hidden
                  className="inline-flex size-16 items-center justify-center rounded-full font-display text-2xl"
                  style={{ background: TONE_HEX[a.tone], color: TONE_INK[a.tone] }}
                >
                  {a.label.slice(0, 2)}
                </span>
                <h3 className="font-sans text-base font-semibold tracking-normal text-ink">{a.label}</h3>
                <p className="num text-xs text-ink-dim">
                  {n === null ? (
                    <span aria-busy="true" className="inline-block h-3 w-16 animate-pulse rounded bg-panel-2" />
                  ) : (
                    `${n} ${n === 1 ? 'person' : 'people'}`
                  )}
                </p>
                <p className="text-sm italic leading-relaxed text-ink-dim">“{a.innerVoice}”</p>
              </li>
            </Reveal>
          )
        })}
      </ul>
      <div className="mt-8">
        <RouteButton to="/population" variant="ghost">
          Meet the population
          <ArrowRight size={16} />
        </RouteButton>
      </div>
    </Section>
  )
}
