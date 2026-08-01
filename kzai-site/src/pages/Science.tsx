import { ArrowRight } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { PopulationScale } from '../components/diagrams/PopulationScale'
import { CalibrationLoop } from '../components/diagrams/CalibrationLoop'
import { ENGINE, GA, STYLIZED_TARGETS } from '../data/science'

export function Science() {
  return (
    <>
      <PageHeader
        eyebrow="Science"
        title="From six agents to a market"
        lede="The six archetypes are the seed, not the ceiling. In July 2026 both milestones on this page shipped: the archetypes were scaled into a full numeric population (M2, criterion met 2026-07-24), and a genetic algorithm found the parameters that make its simulated market statistically realistic — then proved them on data it never trained on (M3, 2026-07-25). The pass criteria below were declared before the results came in; that order is the method."
      />

      <Section
        wide
        eyebrow="Population engine"
        title="Thousands of participants, zero LLM calls per step"
        lede={
          <>
            The current simulation asks six agents what they would do. The
            engine goes further: it <em>generates a population</em> from those
            six archetypes and lets it trade. Prices emerge from who buys and
            who sells — not from a model told what prices do.
          </>
        }
      >
        <Reveal>
          <div className="mb-4">
            <Badge tone="bullish">{ENGINE.statusLabel}</Badge>
          </div>
          <div className="panel rounded-xl p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[900px]">
                <PopulationScale />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            Dot size = capital. The color mix follows the archetype population
            shares; the size distribution follows the power law real holder
            data shows.
          </p>
        </Reveal>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {ENGINE.facts.map((fact, i) => (
            <Reveal key={fact.id} delay={i * 0.06} className="h-full">
              <article className="panel h-full rounded-xl p-6">
                <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">
                  {fact.term}
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                  {fact.plain}
                </p>
                {fact.formula && (
                  <p className="num mt-3 rounded-lg bg-panel-2 px-3 py-2 text-sm text-signature-soft">
                    {fact.formula}
                  </p>
                )}
              </article>
            </Reveal>
          ))}
          <Reveal delay={ENGINE.facts.length * 0.06} className="h-full">
            <article className="panel h-full rounded-xl border border-signature/40 p-6">
              <h3 className="num text-sm font-bold uppercase tracking-wider text-signature">
                The exit criterion
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                {ENGINE.exitCriterion}
              </p>
            </article>
          </Reveal>
        </div>
      </Section>

      <Section
        wide
        eyebrow="Calibration"
        title="A genetic algorithm finds the market's parameters"
        lede="Hand-tuning fifteen coupled parameters is guesswork dressed up as judgment. Instead, a genetic algorithm breeds candidate parameter sets and keeps the ones whose simulated markets look statistically real — then a walk-forward check throws away anything that only wins on the data it trained on."
      >
        <Reveal>
          <div className="mb-4">
            <Badge tone="bullish">{GA.statusLabel}</Badge>
          </div>
          <div className="panel rounded-xl p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[900px]">
                <CalibrationLoop />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            The engine runs in milliseconds, so thousands of candidate markets
            cost nothing. The GA never touches an LLM.
          </p>
        </Reveal>

        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          <Reveal className="h-full">
            <article className="panel h-full rounded-xl p-6">
              <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">
                Fitness is realism
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                {GA.fitnessGloss}
              </p>
            </article>
          </Reveal>
          <Reveal delay={0.06} className="h-full">
            <article className="panel h-full rounded-xl p-6">
              <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">
                Overfitting is rejected by design
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                {GA.walkForwardGloss}
              </p>
            </article>
          </Reveal>
        </div>
      </Section>

      <Section
        eyebrow="The yardstick"
        title="What &ldquo;looks real&rdquo; means"
        lede="Realism is not a vibe — it is scored against the documented statistical signatures of real BTC, with fixed weights declared before calibration ever runs. The walk-forward gate that enforces this is implemented and passing, not planned."
      >
        <Reveal>
          <div className="panel overflow-x-auto rounded-xl">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead>
                <tr className="border-b border-line text-ink-faint">
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    Metric
                  </th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    Real BTC
                  </th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    Weight
                  </th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    In plain language
                  </th>
                </tr>
              </thead>
              <tbody>
                {STYLIZED_TARGETS.map((row) => (
                  <tr key={row.metric} className="border-b border-line/50 last:border-0">
                    <td className="px-5 py-4 font-medium text-ink">{row.metric}</td>
                    <td className="num px-5 py-4 text-signature-soft">{row.real}</td>
                    <td className="num px-5 py-4 text-ink-dim">{row.weight}</td>
                    <td className="px-5 py-4 leading-relaxed text-ink-dim">{row.plain}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Reveal>

        <Reveal delay={0.15}>
          <div className="mt-12 flex flex-wrap items-center gap-3">
            <RouteButton to="/roadmap" variant="ghost">
              Where M2 and M3 sit in the plan
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/technology" variant="ghost">
              What is already shipped
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Reveal>
      </Section>
    </>
  )
}
