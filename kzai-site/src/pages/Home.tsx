import { Hero } from '../components/home/Hero'
import { CrowdTeaser, DayTour, Doors, FamilyRow, Faq, HonestNumber, ResearchRow, YesterdayBand } from '../components/home/Story'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdDay, CrowdLatest, CrowdRecord, Newspaper, People, Scorecard } from '../lib/api'
import { SYMBOL } from '../lib/api'

export function Home() {
  usePageMeta(null)
  // Fetched once here and handed down, so no two sections ask the API for
  // the same day twice. The hero is unchanged.
  const latest = useApi<CrowdLatest>(`/crowd/latest/${SYMBOL}`)
  const people = useApi<People>(`/crowd/people/${SYMBOL}`)
  const record = useApi<CrowdRecord>(`/crowd/record/${SYMBOL}`)
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`)
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${SYMBOL}/${date}` : null)
  const paper = useApi<Newspaper>(date ? `/newspaper/${SYMBOL}/${date}` : null)

  return (
    <>
      <Hero latest={latest} people={people} day={day} />
      <YesterdayBand day={day} record={record} />
      <DayTour day={day} paper={paper} record={record} score={score} />
      <HonestNumber record={record} score={score} />
      <CrowdTeaser people={people} />
      <ResearchRow />
      <FamilyRow />
      <Faq />
      <Doors />
    </>
  )
}
