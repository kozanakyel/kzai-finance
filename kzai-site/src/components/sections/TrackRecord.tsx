import { ArrowRight, Mail } from 'lucide-react'
import { SITE } from '../../data/site'
import { BASELINES, SCORING_RULES, TRACK_RECORD } from '../../data/trackRecord'
import { Section } from '../layout/Section'
import { LinkButton, RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'

export function TrackRecord() {
  return (
    <Section
      id="track-record"
      eyebrow="Proof, not promises"
      title="We publish the score even while it's embarrassing"
      lede="Anyone can claim an accuracy number. KZAI's bet is different: score every daily call in public, against baselines designed to be hard to beat, and call nothing a track record before it has earned the name."
    >
      <div className="grid gap-5 lg:grid-cols-2">
        <Reveal className="h-full">
          <div className="panel h-full rounded-xl p-6 sm:p-8">
            <h3 className="text-lg font-semibold text-ink">
              The rules of the game
            </h3>
            <ul className="mt-4 space-y-3">
              {SCORING_RULES.map((rule) => (
                <li
                  key={rule}
                  className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim"
                >
                  <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                  {rule}
                </li>
              ))}
            </ul>

            <h4 className="num mt-7 text-xs uppercase tracking-[0.16em] text-ink-faint">
              Scored against
            </h4>
            <div className="mt-3 space-y-3">
              {BASELINES.map((b) => (
                <p key={b.id} className="text-sm leading-relaxed text-ink-dim">
                  <span className="num mr-2 font-bold text-ink">{b.label}</span>
                  {b.plain}
                </p>
              ))}
            </div>
          </div>
        </Reveal>

        <Reveal delay={0.08} className="h-full">
          <div className="panel flex h-full flex-col rounded-xl p-6 sm:p-8">
            <h3 className="text-lg font-semibold text-ink">
              Where the record stands · {TRACK_RECORD.asOf}
            </h3>

            <div className="num mt-5 grid grid-cols-3 gap-4">
              <div>
                <p className="text-3xl font-bold text-ink">{TRACK_RECORD.runs}</p>
                <p className="mt-1 text-[11px] uppercase tracking-wider text-ink-faint">
                  runs logged
                </p>
              </div>
              <div>
                <p className="text-3xl font-bold text-ink">
                  {TRACK_RECORD.scoreableDays}
                </p>
                <p className="mt-1 text-[11px] uppercase tracking-wider text-ink-faint">
                  scoreable days
                </p>
              </div>
              <div>
                <p className="text-3xl font-bold text-ink">
                  ~{(TRACK_RECORD.hitRate * 100).toFixed(0)}%
                </p>
                <p className="mt-1 text-[11px] uppercase tracking-wider text-ink-faint">
                  directional hits
                </p>
              </div>
            </div>

            <p className="mt-6 text-sm leading-relaxed text-ink-dim">
              Six days is far below our own{' '}
              {TRACK_RECORD.credibilityFloorDays}-day credibility floor, so we
              call this what it is:{' '}
              <strong className="font-semibold text-ink">
                a plumbing check, not a track record.
              </strong>{' '}
              It proves the scoring machinery works end to end — runs are
              logged, scored and compared exactly as they will be at scale. The
              record itself still has to be earned, one public day at a time.
            </p>

            <p className="mt-4 flex-1 text-sm leading-relaxed text-ink-dim">
              If the numbers stay mediocre, they stay published. That standard
              is the product.
            </p>

            <div className="mt-6 flex flex-wrap items-center gap-3">
              <LinkButton href={`mailto:${SITE.contactEmail}`}>
                <Mail size={15} />
                Get in touch
              </LinkButton>
              <RouteButton to="/roadmap" variant="ghost">
                See the roadmap
                <ArrowRight size={15} />
              </RouteButton>
            </div>
          </div>
        </Reveal>
      </div>
    </Section>
  )
}
