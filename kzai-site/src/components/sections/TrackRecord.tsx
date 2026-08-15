import { ArrowRight, FileText } from 'lucide-react'
import { PAPER } from '../../data/paper'
import {
  RESTART_NOTE,
  SCORING_RULES,
  TRACK_RECORD,
  V1_RECORD,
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
      lede="Anyone can claim an accuracy number. KZAI's first observation window ended in a measured negative result — and instead of burying it, we published it as a paper, removed what failed, and restarted the record from zero. That standard is the product."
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
                  record restarted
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

            <div className="mt-6 rounded-md border border-line bg-panel-2 px-4 py-3">
              <p className="num text-[10px] uppercase tracking-wider text-ink-faint">
                the closed v1 window · {V1_RECORD.window}
              </p>
              <p className="mt-2 text-sm leading-relaxed text-ink-dim">
                <span className="num font-bold text-bearish">
                  {V1_RECORD.hitRate}
                </span>{' '}
                directional accuracy at one day ({V1_RECORD.hitRateDetail})
                against{' '}
                <span className="num font-bold text-ink">
                  {V1_RECORD.neutralBaseline}
                </span>{' '}
                for always-NEUTRAL, over {V1_RECORD.runs} runs.{' '}
                {V1_RECORD.confidenceLine}. Published in full, denominators
                attached.
              </p>
            </div>

            <p className="mt-5 flex-1 text-sm leading-relaxed text-ink-dim">
              Until the new clock has at least{' '}
              {TRACK_RECORD.credibilityFloorDays} verified days behind it, we
              publish the restart date instead of a hit rate:{' '}
              <strong className="font-semibold text-ink">
                a number without its denominator and exclusions is exactly the
                kind of claim this project exists to replace.
              </strong>
            </p>

            <div className="mt-6 flex flex-wrap items-center gap-3">
              <LinkButton
                href={PAPER.pdfPath}
                target="_blank"
                rel="noopener noreferrer"
              >
                <FileText size={15} />
                Read the post-mortem
              </LinkButton>
              <RouteButton to="/science" variant="ghost">
                The full result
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
