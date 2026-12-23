import { LatestResearch } from '../components/ResearchShelf'
import { DaySteps, HeroDaylight, PopulationDial, StatStrip, TwoWays } from '../components/home/Daylight'
import { SealedBox } from '../components/record/Sealed'
import { Container } from '../components/layout/Container'
import { useCoin } from '../hooks/useCoin'
import { FamilyRow, Faq, HonestNumber, ResearchRow } from '../components/home/Story'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdDay, CrowdLatest, CrowdRecord, People, Scorecard } from '../lib/api'


/** The home page as drawn on the design canvas (KZAI · Daylight), then the
 *  record's honest number, the research, the family and the questions. */
export function Home() {
  const SYMBOL = useCoin().symbol
  usePageMeta(null)
  // Fetched once here and handed down, so no two sections ask the API for
  // the same day twice.
  const latest = useApi<CrowdLatest>(`/crowd/latest/${SYMBOL}`)
  const people = useApi<People>(`/crowd/people/${SYMBOL}`)
  const record = useApi<CrowdRecord>(`/crowd/record/${SYMBOL}`)
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`)
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${SYMBOL}/${date}` : null)

  return (
    <>
      <HeroDaylight />
      <LatestResearch />
      <StatStrip day={day} record={record} />
      <PopulationDial latest={latest} people={people} day={day} />
      <DaySteps />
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
