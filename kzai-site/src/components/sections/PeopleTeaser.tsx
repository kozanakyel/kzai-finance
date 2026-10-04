import { ArrowRight } from 'lucide-react'
import { ARCHETYPES, TONE_HEX } from '../../data/personalities'
import type { Archetype } from '../../data/personalities'
import { useApi } from '../../hooks/useApi'
import type { People, Person } from '../../lib/api'
import { titleCase, usd } from '../../lib/format'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { ErrorNote } from '../ui/DataState'
import { Reveal } from '../ui/Reveal'

function cohortLine(rows: Person[] | null): { people: string; equity: string; kinds: string } | null {
  if (rows === null) return null
  const equity = rows.reduce((s, p) => s + (p.equity_usd ?? 0), 0)
  // Sub-types where the population has them (btc-v2); the models otherwise.
  const subtypes = Array.from(new Set(rows.map((p) => p.subtype).filter((x): x is string => Boolean(x))))
  const models = Array.from(new Set(rows.map((p) => p.model.split('/').pop() ?? p.model)))
  return {
    people: `${rows.length} ${rows.length === 1 ? 'person' : 'people'}`,
    equity: rows.some((p) => p.equity_usd !== null) ? usd(equity) : 'n/a',
    kinds: (subtypes.length > 0 ? subtypes.map(titleCase) : models).join(' · '),
  }
}

function ArchetypeCard({ a, rows, index }: { a: Archetype; rows: Person[] | null; index: number }) {
  const color = TONE_HEX[a.tone]
  const live = cohortLine(rows)
  return (
    <Reveal delay={index * 0.06} className="h-full">
      <article className="panel flex h-full flex-col border-l-2 p-6" style={{ borderLeftColor: color }}>
        <div className="flex items-baseline justify-between gap-3">
          <h3 className="text-base font-semibold text-ink">{a.label}</h3>
          <span className="num text-xs font-bold" style={{ color }}>
            {live ? live.people : '…'}
          </span>
        </div>
        <p className="num mt-1 text-[11px] text-ink-faint">
          {live ? `${live.equity} today · ${live.kinds}` : 'cohort size and wallets load from the record'}
        </p>
        <p className="mt-4 text-sm leading-relaxed text-ink-dim">{a.behavior}</p>
        <blockquote className="mt-3 border-l border-line pl-3 text-sm italic leading-relaxed text-ink">
          “{a.innerVoice}”
        </blockquote>
        <p className="mt-4 flex-1" />
        <p className="border-t border-line/60 pt-3 text-xs leading-relaxed text-ink-faint">{a.biases}</p>
      </article>
    </Reveal>
  )
}

export function PeopleTeaser() {
  const people = useApi<People>('/crowd/people')
  const rows = people.status === 'ok' ? people.data.people : null

  return (
    <Section
      id="people"
      wide
      eyebrow="The people"
      title="Six temperaments, one market"
      lede="Every person belongs to one of six behavioral-finance temperaments and to a sub-type within it, with their own wallet, reflexes, reading map, friends and voice — written and reviewed, not rolled. Their decisions matter in proportion to the money they carry, because markets move on money, not headcount."
    >
      {people.status === 'error' && (
        <ErrorNote what="the live cohort sizes" detail={people.detail} httpStatus={people.httpStatus} className="mb-6" />
      )}
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {ARCHETYPES.map((a, i) => (
          <ArchetypeCard key={a.id} a={a} rows={rows ? rows.filter((p) => p.archetype === a.id) : null} index={i} />
        ))}
      </div>

      <Reveal delay={0.2}>
        <div className="mt-10 flex flex-wrap items-center gap-x-4 gap-y-3">
          <p className="text-sm leading-relaxed text-ink-dim">
            Every person has a backstory, a wallet marked to the real close, and words of their own on the record.
          </p>
          <RouteButton to="/people" variant="ghost">
            Meet the crowd
            <ArrowRight size={15} />
          </RouteButton>
        </div>
      </Reveal>
    </Section>
  )
}
