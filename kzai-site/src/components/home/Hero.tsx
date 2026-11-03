import { ArrowRight } from 'lucide-react'
import { Container } from '../layout/Container'
import { RouteButton } from '../ui/Button'
import { ErrorNote } from '../ui/DataState'
import { KylixCrowd } from './KylixCrowd'
import { pickQuotes } from '../diagrams/CrowdFlow'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdDay, CrowdLatest, People } from '../../lib/api'
import { SITE } from '../../data/site'

export function Hero({
  latest,
  people,
  day,
}: {
  latest: ApiState<CrowdLatest>
  people: ApiState<People>
  day: ApiState<CrowdDay>
}) {
  const run = latest.status === 'ok' ? latest.data.run : undefined
  const rows = people.status === 'ok' ? people.data.people : undefined
  const dayData = day.status === 'ok' ? day.data : undefined
  const quoted = pickQuotes(dayData?.messages ?? []).map((q) => q.from)

  return (
    <section aria-labelledby="hero-h">
      <Container>
        <div className="flex flex-wrap items-center gap-12 py-12 sm:py-16 lg:gap-14">
          <div className="flex min-w-0 flex-[1_1_440px] flex-col gap-6">
            <p className="eyebrow">{SITE.eyebrow}</p>
            <h1 id="hero-h" className="text-[40px] leading-[1.02] tracking-[-0.015em] text-ink sm:text-6xl lg:text-[80px]">
              {SITE.slogan}
            </h1>
            <p className="max-w-[34em] text-lg leading-relaxed text-ink sm:text-xl">{SITE.thesis}</p>
            <div className="flex flex-wrap gap-3.5 pt-1">
              <RouteButton to="/today">
                See today’s run
                <ArrowRight size={16} />
              </RouteButton>
              <RouteButton to="/how-it-works" variant="ghost">
                How the simulation works
              </RouteButton>
            </div>
          </div>

          <div className="min-w-0 flex-[1_1_340px] lg:max-w-[580px]">
            <KylixCrowd run={run} people={rows} day={dayData} quoted={quoted} />
            {people.status === 'error' && (
              <ErrorNote what="the people" detail={people.detail} httpStatus={people.httpStatus} className="mt-4" />
            )}
            {day.status === 'error' && (
              <ErrorNote what="the day's words" detail={day.detail} httpStatus={day.httpStatus} className="mt-4" />
            )}
            {latest.status === 'error' && (
              <ErrorNote what="the newest run" detail={latest.detail} httpStatus={latest.httpStatus} className="mt-4" />
            )}
          </div>
        </div>
      </Container>
    </section>
  )
}
