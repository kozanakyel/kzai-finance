import { ArrowDown, Mail } from 'lucide-react'
import { Container } from '../layout/Container'
import { LinkButton } from '../ui/Button'
import { PressureHub } from '../diagrams/PressureHub'
import { SITE } from '../../data/site'

export function Hero() {
  return (
    <section className="relative overflow-hidden">
      <div className="grid-bg pointer-events-none absolute inset-0 opacity-[0.35]" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_55%_at_50%_0%,rgba(194,118,79,0.09),transparent_70%)]" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-bg to-transparent" />

      <Container className="relative">
        <div className="py-20 sm:py-28">
          <p className="num mb-5 inline-flex items-center gap-2 rounded-full border border-line bg-panel px-3 py-1.5 text-[11px] uppercase tracking-[0.16em] text-ink-dim">
            <span className="inline-block size-1.5 rounded-full bg-bullish" />
            v1 post-mortem published · record restarted 2026-08-15
          </p>

          <h1 className="max-w-4xl text-4xl font-semibold leading-[1.08] text-ink sm:text-5xl lg:text-6xl">
            AI agents that think like{' '}
            <span className="text-signature-soft">market participants</span>
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-ink-dim sm:text-xl">
            {SITE.thesis} Six behavioral archetypes, weighted by the capital
            they actually control, reason about the same market — and their
            aggregated decisions become a measurable pressure index.
          </p>

          <div className="mt-9 flex flex-wrap items-center gap-3">
            <LinkButton href="#problem">
              See how it works
              <ArrowDown size={15} />
            </LinkButton>
            <LinkButton href={`mailto:${SITE.contactEmail}`} variant="ghost">
              <Mail size={15} />
              Get in touch
            </LinkButton>
          </div>
        </div>

        <div className="pb-16 sm:pb-24">
          <div className="panel rounded-xl p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[680px]">
                <PressureHub />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            Line thickness = share of total market capital. The Whale is 3% of
            the participants and the thickest line on the diagram. This is the
            aggregation step of a longer chain — the full pipeline lives on the
            Technology page.
          </p>
        </div>
      </Container>
    </section>
  )
}
