import { Field } from '../components/home/Field'
import { LatestResearch } from '../components/ResearchShelf'
import { DaySteps, PopulationDial, StatStrip, TwoWays } from '../components/home/Daylight'
import { SealedBox } from '../components/record/Sealed'
import { Container } from '../components/layout/Container'
import { useSyncExternalStore } from 'react'
import { useCoin } from '../hooks/useCoin'
import { coinOf, type Coin } from '../lib/coins'
import { FamilyRow, Faq, HonestNumber, ResearchRow } from '../components/home/Story'
import { empty } from '../lib/homeRead'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdDay, CrowdLatest, CrowdRecord, People, Scorecard } from '../lib/api'


// BrowserRouter defers transitions. Read the selected arena synchronously on
// menu picks and history navigation so the old numbers never paint under a new URL.
function subscribe(onChange: () => void) {
  window.addEventListener('popstate', onChange)
  window.addEventListener('arena-change', onChange)
  return () => {
    window.removeEventListener('popstate', onChange)
    window.removeEventListener('arena-change', onChange)
  }
}
function selectedCoin() {
  return coinOf(new URLSearchParams(window.location.search).get('coin'))
}

/** The home page as drawn on the design canvas (KZAI · Daylight), then the
 *  record's honest number, the research, the family and the questions. */
export function Home() {
  const route = useCoin()
  const coin = useSyncExternalStore(subscribe, selectedCoin, () => coinOf(route.id))
  return <Arena key={coin.symbol} coin={coin} />
}

function Arena({ coin }: { coin: Coin }) {
  const SYMBOL = coin.symbol
  usePageMeta(null)
  // Fetched once here and handed down, so no two sections ask the API for
  // the same day twice.
  const latest = useApi<CrowdLatest>(`/crowd/latest/${SYMBOL}`, true)
  const people = useApi<People>(`/crowd/people/${SYMBOL}`, true)
  const record = useApi<CrowdRecord>(`/crowd/record/${SYMBOL}`, true)
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`, true)
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const scoreDate = score.status === 'ok' && score.refreshFailed
    ? score.data.crowds.find(c => c.population_id === score.data.live_population)?.last_day : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${SYMBOL}/${date}` : null, true)

  return (
    <>
      <Field coin={coin} run={latest.status === "ok" ? latest.data.run : undefined} day={day} record={record.status === "ok" ? record.data : undefined} />
      <StatStrip coin={coin} latest={latest} record={record} />
      <details className="mx-auto max-w-6xl p-5"><summary className="cursor-pointer">Explore the population and its relationships</summary><PopulationDial latest={latest} people={people} day={day} /></details>
      <LatestResearch />
      <DaySteps />
      {score.status !== 'ok' || score.refreshFailed || !score.data.crowds.length ? (
        <div className="mx-auto max-w-6xl px-5 py-4" role="status">
          {score.status === 'loading' ? 'Loading scorecard…'
            : empty(score) || (score.status === 'ok' && !score.data.crowds.length) ? 'No scored days yet.'
            : scoreDate ? `Refresh failed · Last scorecard: ${scoreDate}`
            : 'Scorecard refresh failed. Try again later.'}
        </div>
      ) : null}
      <TwoWays record={record} score={score} />
      <section aria-label="Sealed record" className="border-t border-hair">
        <Container className="py-10 sm:py-12">
          <SealedBox />
        </Container>
      </section>
      <HonestNumber record={record} score={score} />
      <ResearchRow />
      <FamilyRow />
      <Faq />
    </>
  )
}
