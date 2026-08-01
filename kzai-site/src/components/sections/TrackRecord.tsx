import { ArrowRight, Mail } from 'lucide-react'
import { SITE } from '../../data/site'
import {
  BASELINES,
  ENGINE_VERSIONS,
  RESTART_NOTE,
  SCORING_RULES,
  TRACK_RECORD,
} from '../../data/trackRecord'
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

            <div className="num mt-5 grid grid-cols-2 gap-4">
              <div>
                <p className="text-3xl font-bold text-ink">
                  {TRACK_RECORD.clockRestartedOn}
                </p>
                <p className="mt-1 text-[11px] uppercase tracking-wider text-ink-faint">
                  clock restarted
                </p>
              </div>
              <div>
                <p className="text-3xl font-bold text-ink">
                  {TRACK_RECORD.credibilityFloorDays} days
                </p>
                <p className="mt-1 text-[11px] uppercase tracking-wider text-ink-faint">
                  credibility floor
                </p>
              </div>
            </div>

            <div className="mt-6 space-y-2">
              {ENGINE_VERSIONS.map((v) => (
                <p key={v.id} className="text-sm leading-relaxed text-ink-dim">
                  <span className="num mr-2 font-bold text-ink">{v.tag}</span>
                  {v.plain}
                </p>
              ))}
            </div>

            <p className="mt-6 text-sm leading-relaxed text-ink-dim">
              The record is being rebuilt from zero under the two engine
              versions above. Until the new clock has at least{' '}
              {TRACK_RECORD.credibilityFloorDays} verified days behind it, we
              publish the restart date instead of a hit rate:{' '}
              <strong className="font-semibold text-ink">
                a number without its denominator and exclusions is exactly the
                kind of claim this product exists to replace.
              </strong>
            </p>

            <p className="mt-4 flex-1 text-sm leading-relaxed text-ink-dim">
              If the numbers turn out mediocre, they stay published. That
              standard is the product.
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

      <Reveal delay={0.12}>
        <div className="panel mt-5 rounded-xl border border-warn/30 p-6 sm:p-8">
          <h3 className="num text-sm font-bold uppercase tracking-wider text-warn">
            {RESTART_NOTE.title}
          </h3>
          <div className="mt-3 max-w-3xl space-y-3">
            {RESTART_NOTE.paragraphs.map((p) => (
              <p key={p} className="text-sm leading-relaxed text-ink-dim">
                {p}
              </p>
            ))}
          </div>
        </div>
      </Reveal>
    </Section>
  )
}
