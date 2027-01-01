import { Field } from '../components/home/Field'
import { LatestResearch } from '../components/ResearchShelf'
import { Method } from '../components/home/Method'
import { useSyncExternalStore } from 'react'
import { useCoin } from '../hooks/useCoin'
import { coinOf, type Coin } from '../lib/coins'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdDay, CrowdLatest, CrowdRecord, Scorecard } from '../lib/api'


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

/** One close, in six parts: the headline and the circle; outlook, trades and flow; the last
 *  closes; the day's paper (all in Field); the latest study; the method and the other pages. */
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
  const record = useApi<CrowdRecord>(`/crowd/record/${SYMBOL}`, true)
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`, true)
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${SYMBOL}/${date}` : null, true)

  return (
    <>
      <Field coin={coin} run={latest.status === 'ok' ? latest.data.run : undefined} day={day} record={record.status === 'ok' ? record.data : undefined} />
      <LatestResearch />
      <Method coin={coin} latest={latest} record={record} score={score} />
    </>
  )
}
