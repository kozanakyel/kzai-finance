import { Hero } from '../components/home/Hero'
import { LiveStrip } from '../components/home/LiveStrip'
import { Arenas, ResearchTeaser, StepCards } from '../components/home/Static'
import { TodayBand } from '../components/home/TodayBand'
import { PopulationTeaser } from '../components/home/PopulationTeaser'
import { Family } from '../components/sections/Family'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdDay, CrowdLatest, People } from '../lib/api'

export function Home() {
  usePageMeta(null)
  // Fetched once here and handed down, so the hero, the strip and the band
  // never ask the API for the same day twice.
  const latest = useApi<CrowdLatest>('/crowd/latest')
  const people = useApi<People>('/crowd/people')
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${date}` : null)

  return (
    <>
      <Hero latest={latest} people={people} day={day} />
      <LiveStrip latest={latest} day={day} />
      <StepCards />
      <Arenas />
      <TodayBand day={day} />
      <PopulationTeaser people={people} />
      <ResearchTeaser />
      <Family />
    </>
  )
}
