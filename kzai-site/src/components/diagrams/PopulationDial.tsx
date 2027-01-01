import { useState } from 'react'
import { Container } from '../layout/Container'
import { ARCHETYPES } from '../../data/personalities'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdDay, CrowdLatest, People } from '../../lib/api'
import { problem } from '../../lib/homeRead'
import { CrowdDial, GlyphIcon } from './CrowdDial'

/** The crowd dial beside its temperaments: one stored day replayed, one temperament at a time. */
export function PopulationDial({ latest, people, day }: { latest: ApiState<CrowdLatest>; people: ApiState<People>; day: ApiState<CrowdDay> }) {
  const [focus, setFocus] = useState<string | null>(null)
  const rows = people.status === 'ok' ? people.data.people : undefined
  const dayData = day.status === 'ok' ? day.data : undefined
  const counts = ARCHETYPES.map((a) => ({ a, n: rows ? rows.filter((p) => p.archetype === a.id).length : null })).filter((c) => c.n !== 0)
  const total = rows?.length
  const peopleNotice = people.status !== 'ok' ? problem(people)
    : !total ? 'No people stored yet.' : people.refreshFailed ? `Refresh failed · Last roster: ${people.data.as_of ?? 'date unavailable'}` : null
  const dayNotice = dayData && !dayData.people.length ? 'No activity stored for this close.'
    : day.status === 'ok' && day.refreshFailed ? `Refresh failed · Last activity: ${day.data.run.simulation_date}`
    : day.status !== 'ok' ? problem(day) ?? problem(latest) : null
  return (
    <section aria-labelledby="pop-h">
      <Container className="grid items-center gap-10 py-8 lg:grid-cols-2 lg:gap-16">
        <div className="flex flex-col items-center gap-4">
          {peopleNotice && <p role="status">Population · {peopleNotice}</p>}
          {dayNotice && <p role="status">Daily activity · {dayNotice}</p>}
          {!!total && <>
          <div className="w-full max-w-[560px]">
            <CrowdDial people={rows} day={dayData} focus={focus} />
          </div>
          <div className="num flex max-w-[560px] flex-wrap gap-x-[18px] gap-y-1.5 text-[11.5px] text-ink/55">
            <span>size = money held</span>
            <span>faded = asleep</span>
            <span>ring = traded</span>
            <span>solid line = post</span>
            <span>dashed = message</span>
            <span>dotted = group</span>
            <span className="text-sea">10 s loop · replays the stored day</span>
          </div>
          </>}
        </div>
        <div className="flex flex-col gap-4">
          <p className="eyebrow">The population</p>
          <h2 id="pop-h" className="display m-0 text-[34px] leading-[1.06] sm:text-5xl">
            {total ? `One market. ${total === 38 ? 'Thirty-eight' : total} minds.` : 'The people in this market'}
          </h2>
          {!!total && <>
          <ul role="list" aria-label="Bring one temperament forward" className="m-0 list-none p-0">
            {counts.map(({ a, n }) => {
              const on = focus === a.id
              return (
                <li key={a.id}>
                  <button
                    type="button"
                    aria-pressed={on}
                    onClick={() => setFocus(on ? null : a.id)}
                    className={`flex w-full items-center gap-3.5 border-t border-hair py-3 text-left transition-colors hover:bg-ink/[0.03] ${on ? 'bg-ink/[0.05]' : ''}`}
                  >
                    <span className="flex w-[22px] justify-center">
                      <GlyphIcon archetype={a.id} size={16} />
                    </span>
                    <span className="text-base">{a.label.replace('Investor', 'investor').replace('Trader', 'trader').replace('Seller', 'seller').replace(' / Accumulator', ' / accumulator')}</span>
                    <span className="display ml-auto text-[34px] leading-[34px]">{n ?? '—'}</span>
                  </button>
                </li>
              )
            })}
          </ul>
          <p className="num text-[11.5px] text-ink-soft">Tap a temperament to bring it forward in the dial.</p>
          </>}
        </div>
      </Container>
    </section>
  )
}
