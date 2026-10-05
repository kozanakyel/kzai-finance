import { ArrowRight } from 'lucide-react'
import { SCORING_RULES, TRACK_RECORD } from '../../data/trackRecord'
import { useApi } from '../../hooks/useApi'
import type { CrowdRecord } from '../../lib/api'
import { pctSigned, usdSigned } from '../../lib/format'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { CredibilityBanner } from '../ui/CredibilityBanner'
import { ApiBoundary } from '../ui/DataState'
import { Reveal } from '../ui/Reveal'
import { Stat } from '../ui/Stat'

export function RecordTeaser() {
  const rec = useApi<CrowdRecord>('/crowd/record')

  return (
    <Section
      id="record"
      eyebrow="What we score"
      title="Money first, direction second — published either way"
      lede="The crowd is scored on whether its cohorts make money against buy-and-hold, whether the market-maker book profits from it, and whether its activity tracks how much the market actually moves. Direction at ±1% comes last and always carries its denominator."
    >
      <div className="grid gap-5 lg:grid-cols-2">
        <Reveal className="h-full">
          <div className="panel h-full p-6 sm:p-8">
            <h3 className="text-lg font-semibold text-ink">The rules of the game</h3>
            <ul className="mt-4 space-y-3">
              {SCORING_RULES.map((rule) => (
                <li key={rule} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim">
                  <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                  {rule}
                </li>
              ))}
            </ul>
          </div>
        </Reveal>

        <Reveal delay={0.08} className="h-full">
          <div className="flex h-full flex-col gap-4">
            <ApiBoundary state={rec} what="the scored record" lines={5}>
              {({ record, is_credible, min_credible_sample }) => (
                <>
                  {!is_credible && (
                    <CredibilityBanner nScored={record.n_days_scored} floor={min_credible_sample} />
                  )}
                  <div className="grid grid-cols-2 gap-4">
                    <Stat
                      label="days scored"
                      value={record.n_days_scored}
                      sub={`${record.n_runs} runs stored · ${record.first_day ?? 'n/a'} → ${record.last_day ?? 'n/a'}`}
                    />
                    <Stat
                      label="crowd P&L"
                      value={pctSigned(record.crowd_pnl_pct)}
                      sub={`buy-and-hold ${pctSigned(record.buy_and_hold_pct)} over the same days`}
                      tone={
                        record.crowd_pnl_pct === null ? 'dim' : record.crowd_pnl_pct >= 0 ? 'bullish' : 'bearish'
                      }
                    />
                    <Stat
                      label="market-maker P&L"
                      value={usdSigned(record.mm_pnl_usd)}
                      sub={`of which fees ${usdSigned(record.mm_fee_income_usd)}`}
                      size="md"
                    />
                    <Stat
                      label="credibility floor"
                      value={`${TRACK_RECORD.credibilityFloorDays} days`}
                      sub="a constant, labelled: below it nothing here is evidence"
                      size="md"
                      tone="dim"
                    />
                  </div>
                </>
              )}
            </ApiBoundary>
            <p className="flex-1 text-sm leading-relaxed text-ink-dim">
              {rec.status === 'ok' && rec.data.record.first_day
                ? `Population ${rec.data.record.population_id} started ${rec.data.record.first_day} from fresh wallets.`
                : 'Each population starts from fresh wallets.'}{' '}
              Until it has {TRACK_RECORD.credibilityFloorDays} scored days behind it, every number is plumbing, not
              proof —{' '}
              <strong className="font-semibold text-ink">
                a number without its denominator and its exclusions is exactly the kind of claim this
                project exists to replace.
              </strong>
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <RouteButton to="/record" variant="ghost">
                The full record
                <ArrowRight size={15} />
              </RouteButton>
            </div>
          </div>
        </Reveal>
      </div>
    </Section>
  )
}
