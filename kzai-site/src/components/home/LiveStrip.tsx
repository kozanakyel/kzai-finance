import { Container } from '../layout/Container'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdDay, CrowdLatest } from '../../lib/api'
import { PIPELINE_TIME, SYMBOL } from '../../lib/api'

type Cell = { label: string; endpoint: string; value: string | null; error?: string }

function value<T>(state: ApiState<T>, pick: (d: T) => string): { value: string | null; error?: string } {
  if (state.status === 'ok') return { value: pick(state.data) }
  if (state.status === 'error') return { value: null, error: state.detail }
  return { value: null }
}

/** Five live numbers on a black band: label, value, the endpoint it came from. */
export function LiveStrip({ latest, day }: { latest: ApiState<CrowdLatest>; day: ApiState<CrowdDay> }) {
  const cells: Cell[] = [
    { label: 'Today · BTC arena', endpoint: `/crowd/latest/${SYMBOL}`, ...value(latest, (d) => `${d.run.simulation_date} · ${PIPELINE_TIME}`) },
    { label: 'The crowd', endpoint: `/crowd/latest/${SYMBOL}`, ...value(latest, (d) => `${d.run.n_personas} people`) },
    {
      label: 'Awake today',
      endpoint: `/crowd/latest/${SYMBOL}`,
      ...value(latest, (d) => `${d.run.n_personas - d.run.heads_asleep} of ${d.run.n_personas}`),
    },
    {
      label: 'Spoke today',
      endpoint: `/crowd/days/${SYMBOL}/{date}`,
      ...value(day, (d) => `${new Set(d.messages.map((m) => m.from)).size} of ${d.run.n_personas}`),
    },
    {
      label: 'Days on the record',
      endpoint: `/crowd/latest/${SYMBOL}`,
      ...value(latest, (d) => `${d.n_days_stored} ${d.n_days_stored === 1 ? 'day' : 'days'}, misses kept`),
    },
  ]

  return (
    <section aria-label="Live from the API" className="pb-16 sm:pb-20">
      <Container>
        <dl className="grid grid-cols-1 rounded-[4px] bg-ink sm:grid-cols-2 lg:grid-cols-5">
          {cells.map((c, i) => (
            <div
              key={c.label}
              className={`flex flex-col gap-2 px-6 py-5 ${i > 0 ? 'border-t border-[#3a322b] lg:border-l lg:border-t-0' : ''}`}
            >
              <dt className="num text-xs font-medium uppercase tracking-[0.08em] text-saffron">{c.label}</dt>
              <dd className="text-xl text-paper">
                {c.value ?? (c.error ? <span className="text-sm text-paper-dim">not available: {c.error}</span> : <span aria-busy="true" className="inline-block h-4 w-32 animate-pulse rounded bg-paper/15"><span className="sr-only">Loading…</span></span>)}
              </dd>
              <dd className="num text-xs text-paper-dim">{c.endpoint}</dd>
            </div>
          ))}
        </dl>
      </Container>
    </section>
  )
}
