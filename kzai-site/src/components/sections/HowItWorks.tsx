import { ArrowRight } from 'lucide-react'
import { PIPELINE } from '../../data/pipeline'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'

export function HowItWorks() {
  return (
    <Section
      id="how-it-works"
      eyebrow="How a day works"
      title="From the morning paper to one accountable verdict"
      lede="Prices, a six-theme newspaper and five sentiment scores go in. A crowd of people with wallets, memories and opinions reads, talks and decides. What comes out is what the ledger filled — a verdict that is arithmetic over their money — with what they said printed beside it, never counted."
    >
      <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-5">
        {PIPELINE.map((step, i) => (
          <Reveal key={step.id} delay={i * 0.08} className="h-full">
            <li className="panel relative h-full p-6">
              <span className="num text-xs font-bold text-signature">{String(i + 1).padStart(2, '0')}</span>
              {i < PIPELINE.length - 1 && (
                <ArrowRight size={15} className="absolute right-4 top-6 text-ink-faint max-lg:hidden" aria-hidden />
              )}
              <h3 className="mt-3 text-base font-semibold leading-snug text-ink">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-dim">{step.plain}</p>
              <p className="mt-3 text-xs leading-relaxed text-ink-faint">{step.detail}</p>
            </li>
          </Reveal>
        ))}
      </ol>

      <Reveal delay={0.2}>
        <div className="mt-10">
          <RouteButton to="/technology" variant="ghost">
            Read the full nine-step chain
            <ArrowRight size={15} />
          </RouteButton>
        </div>
      </Reveal>
    </Section>
  )
}
