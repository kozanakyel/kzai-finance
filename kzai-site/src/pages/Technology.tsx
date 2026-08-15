import { ArrowRight } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { PipelineFlow } from '../components/diagrams/PipelineFlow'
import { NewspaperFlow } from '../components/diagrams/NewspaperFlow'
import { CADENCE_LINE, DELIVERABLES, ENGINEERING_RULES, TECH_LAYERS } from '../data/technology'
import { DIGEST_NOTE } from '../data/newspaper'

export function Technology() {
  return (
    <>
      <PageHeader
        eyebrow="Technology"
        title="How it is built"
        lede="Since the 2026-08-15 reset the system is one thing: the daily simulation. Three layers with an enforced dependency direction, a multi-provider price abstraction, six-source news triangulation, and a simulation chain whose math layers never call an LLM. Every one of those phrases is unpacked below."
      />

      <Section
        eyebrow="Architecture"
        title="Three layers, one direction"
        lede="The input layer writes the day's newspaper, the simulation chain produces the verdict, and the scoring layer grades it against the next real close. Data only ever flows forward: the layer that grades the results can never be touched by the layers being graded."
      >
        <div className="grid gap-5 sm:grid-cols-2">
          {TECH_LAYERS.map((layer, i) => (
            <Reveal key={layer.id} delay={i * 0.08} className="h-full">
              <article className="panel relative h-full overflow-hidden rounded-xl p-6">
                <span
                  aria-hidden
                  className="num pointer-events-none absolute -right-2 -top-4 text-7xl font-bold text-ink/5"
                >
                  {i + 1}
                </span>
                <div className="flex items-center gap-3">
                  <span className="num text-xs uppercase tracking-[0.16em] text-signature">
                    {layer.phase}
                  </span>
                  <Badge tone="bullish">shipped</Badge>
                </div>
                <h3 className="mt-3 text-lg font-semibold text-ink">
                  {layer.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-ink-dim">
                  {layer.plain}
                </p>
                <ul className="mt-5 space-y-2 border-t border-line/60 pt-4">
                  {layer.points.map((point) => (
                    <li
                      key={point}
                      className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim"
                    >
                      <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                      {point}
                    </li>
                  ))}
                </ul>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="Deliverables"
        title="What comes out of it"
        lede={`${CADENCE_LINE} Both documents are assembled from the same database rows the record is scored on — so a report can never say more than the record does.`}
      >
        <div className="grid gap-5 sm:grid-cols-2">
          {DELIVERABLES.map((d, i) => (
            <Reveal key={d.id} delay={i * 0.08} className="h-full">
              <article className="panel h-full rounded-xl p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="text-lg font-semibold text-ink">{d.title}</h3>
                  <span className="num text-[10px] uppercase tracking-wider text-ink-faint">
                    {d.cadence}
                  </span>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                  {d.plain}
                </p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        wide
        eyebrow="The full chain"
        title="Every step of one daily run"
        lede="The hero diagram on the overview page shows the aggregation step. This is the whole chain: a six-source newspaper and a market snapshot feed a scenario oracle, six agents react in parallel, pure math aggregates them, and two adversarial layers — the market maker and the game theorist — interrogate the result before a weighted vote settles it."
      >
        <Reveal>
          <div className="panel rounded-xl p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[980px]">
                <PipelineFlow />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            Amber AGENT tags mark the reasoning agents — one language-model
            call each. Green MATH tags mark the deterministic stages: agents
            too, but they never call a model, so the same inputs always give
            the same numbers. Dashed lines: the oracle&rsquo;s scenarios also
            reach the market maker and the game theorist.
          </p>
        </Reveal>
      </Section>

      <Section
        eyebrow="The newspaper"
        title="One newspaper, six skeptical sources"
        lede="Every day the system writes itself a newspaper. Six independent search tools each answer a question matched to their strengths, the answers are triangulated against each other, and the resulting sentiment is what the agents actually read. When five of six sources agree, confidence is high. When they disagree, that disagreement is the signal."
      >
        <Reveal>
          <div className="panel rounded-xl p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[760px]">
                <NewspaperFlow />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            The green box shipped 2026-08-01: each archetype reads its own
            slice of the paper. {DIGEST_NOTE}
          </p>
        </Reveal>
      </Section>

      <Section
        eyebrow="Engineering rules"
        title="The constraints that keep it honest"
        lede="Each rule exists for the same reason: a system that grades itself in public cannot afford a single place where a result could be nudged."
      >
        <div className="grid gap-5 sm:grid-cols-2">
          {ENGINEERING_RULES.map((rule, i) => (
            <Reveal key={rule.id} delay={i * 0.06} className="h-full">
              <article
                className={`panel h-full rounded-xl p-6 ${
                  rule.featured ? 'border border-signature/40' : ''
                }`}
              >
                <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">
                  {rule.term}
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                  {rule.plain}
                </p>
              </article>
            </Reveal>
          ))}
        </div>

        <Reveal delay={0.2}>
          <div className="mt-12 flex flex-wrap items-center gap-3">
            <RouteButton to="/science" variant="ghost">
              Where this is going
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/roadmap" variant="ghost">
              What ships next
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/#track-record" variant="ghost">
              How it is scored
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Reveal>
      </Section>
    </>
  )
}
