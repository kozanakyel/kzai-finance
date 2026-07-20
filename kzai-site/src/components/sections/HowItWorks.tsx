import { ArrowRight } from 'lucide-react'
import { PIPELINE } from '../../data/pipeline'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'

export function HowItWorks() {
  return (
    <Section
      id="how-it-works"
      eyebrow="How it works"
      title="From raw market to one accountable verdict"
      lede="Price, news and sentiment go in. Six simulated market participants argue about it. What comes out is a measurable read on who is pushing the market, with how much money — and who is about to get trapped."
    >
      <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {PIPELINE.map((step, i) => (
          <Reveal key={step.id} delay={i * 0.08} className="h-full">
            <li className="panel relative h-full rounded-xl p-6">
              <span className="num text-xs font-bold text-signature">
                {String(i + 1).padStart(2, '0')}
              </span>
              {(i + 1) % 3 !== 0 && i < PIPELINE.length - 1 && (
                <ArrowRight
                  size={15}
                  className="absolute right-4 top-6 text-ink-faint max-lg:hidden"
                  aria-hidden
                />
              )}
              <h3 className="mt-3 text-base font-semibold leading-snug text-ink">
                {step.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-dim">
                {step.plain}
              </p>
              <p className="mt-3 text-xs leading-relaxed text-ink-faint">
                {step.detail}
              </p>
            </li>
          </Reveal>
        ))}
      </ol>

      <Reveal delay={0.2}>
        <div className="mt-10">
          <RouteButton to="/technology" variant="ghost">
            Read the full architecture
            <ArrowRight size={15} />
          </RouteButton>
        </div>
      </Reveal>
    </Section>
  )
}
