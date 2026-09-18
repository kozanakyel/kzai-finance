import { ArrowDown, ArrowRight } from 'lucide-react'
import { Container } from '../layout/Container'
import { LinkButton, RouteButton } from '../ui/Button'
import { ErrorNote } from '../ui/DataState'
import { TrapBadge, VerdictBadge } from '../ui/VerdictBadge'
import { CrowdFlow } from '../diagrams/CrowdFlow'
import { useApi } from '../../hooks/useApi'
import type { CrowdLatest, People } from '../../lib/api'
import { PIPELINE_TIME } from '../../lib/api'
import { ratioPctSigned } from '../../lib/format'
import { SITE } from '../../data/site'
import { TRACK_RECORD } from '../../data/trackRecord'

function Badge({ latest }: { latest: ReturnType<typeof useApi<CrowdLatest>> }) {
  let tail = 'loading the record…'
  let dot = 'bg-ink-faint'
  if (latest.status === 'ok') {
    tail = `${latest.data.n_days_stored} ${latest.data.n_days_stored === 1 ? 'day' : 'days'} stored · newest ${latest.data.run.simulation_date}`
    dot = 'bg-bullish'
  } else if (latest.status === 'error') {
    tail = latest.httpStatus === 404 ? 'no day stored yet' : 'record unavailable'
    dot = 'bg-warn'
  }
  return (
    <p className="num mb-5 inline-flex items-center gap-2 rounded-full border border-line bg-panel px-3 py-1.5 text-[11px] uppercase tracking-[0.16em] text-ink-dim">
      <span className={`inline-block size-1.5 rounded-full ${dot}`} />
      live record since {TRACK_RECORD.liveSince} · {tail}
    </p>
  )
}

function VerdictStrip({ latest }: { latest: ReturnType<typeof useApi<CrowdLatest>> }) {
  if (latest.status === 'loading' || latest.status === 'idle') {
    return (
      <div className="panel animate-pulse px-5 py-4" aria-busy="true">
        <span className="sr-only">Loading the newest run…</span>
        <div className="h-3 w-2/3 bg-panel-2" />
      </div>
    )
  }
  if (latest.status === 'error') {
    return (
      <div className="space-y-3">
        <ErrorNote what="the newest run" detail={latest.detail} httpStatus={latest.httpStatus} />
        {latest.httpStatus === 404 && (
          <p className="text-sm leading-relaxed text-ink-dim">
            The record starts with the first stored day. The pipeline runs at {PIPELINE_TIME}.
          </p>
        )}
      </div>
    )
  }
  const { run, verdict_line } = latest.data
  return (
    <div className="panel px-5 py-4 sm:px-6">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
        <span className="num text-xs uppercase tracking-[0.16em] text-ink-faint">{run.simulation_date}</span>
        <VerdictBadge verdict={run.verdict} />
        <span className="num text-sm text-ink">
          heads <strong>{run.heads_buy}</strong> buy · <strong>{run.heads_sell}</strong> sell ·{' '}
          <strong>{run.heads_hold}</strong> hold
        </span>
        <span className="num text-sm text-ink">
          net flow <strong>{ratioPctSigned(run.flow_ratio)}</strong> of equity
        </span>
        <TrapBadge side={run.trap_side} />
      </div>
      <p className="num mt-3 text-xs leading-relaxed text-ink-dim">{verdict_line}</p>
    </div>
  )
}

export function Hero() {
  const latest = useApi<CrowdLatest>('/crowd/latest')
  const people = useApi<People>('/crowd/people')

  return (
    <section className="relative overflow-hidden">
      <div className="grid-bg pointer-events-none absolute inset-0 opacity-[0.35]" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_55%_at_50%_0%,rgba(194,118,79,0.09),transparent_70%)]" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-bg to-transparent" />

      <Container className="relative">
        <div className="py-20 sm:py-28">
          <Badge latest={latest} />

          <h1 className="max-w-4xl text-4xl font-semibold leading-[1.08] text-ink sm:text-5xl lg:text-6xl">
            {SITE.slogan}
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-ink-dim sm:text-xl">{SITE.thesis}</p>

          <div className="mt-9 flex flex-wrap items-center gap-3">
            <RouteButton to="/today">
              See today’s crowd
              <ArrowRight size={15} />
            </RouteButton>
            <LinkButton href="#how-it-works" variant="ghost">
              How a day works
              <ArrowDown size={15} />
            </LinkButton>
          </div>

          <div className="mt-10 max-w-3xl">
            <VerdictStrip latest={latest} />
          </div>
        </div>

        <div className="pb-16 sm:pb-24">
          <div className="panel p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[760px]">
                <CrowdFlow
                  run={latest.status === 'ok' ? latest.data.run : undefined}
                  people={people.status === 'ok' ? people.data.people : undefined}
                />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            Block height and line thickness = share of the crowd’s money today. Orders pass the
            ledger, the market-maker book takes the other side, and the verdict is net flow against a
            margin. Every figure comes from the stored run; with no run stored, the diagram shows no
            numbers.
          </p>
        </div>
      </Container>
    </section>
  )
}
