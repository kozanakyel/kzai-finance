import { ArrowRight, FileText } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'
import { PAPERS } from '../../data/paper'
import { HONESTY_RULES } from '../../data/trackRecord'

const STEPS = [
  { title: 'Cast the crowd', body: 'A named population, each with a temperament, a memory and a voice.' },
  { title: 'Hand them the day', body: 'A daily paper of real news, sorted into sections.' },
  { title: 'Each decides alone', body: 'In character, with their own reasons.' },
  { title: 'Code does the maths', body: 'Orders fill at the real close. The analyst explains and never votes.' },
  { title: 'Publish and score', body: 'Every run is appended to the record, misses included.' },
] as const

export function StepCards() {
  return (
    <Section eyebrow="How the simulation works" title="Five steps, every day." className="pt-0 sm:pt-0">
      <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {STEPS.map((s, i) => (
          <Reveal key={s.title} delay={i * 0.05} className="h-full">
            <li className="panel flex h-full flex-col gap-2 p-6">
              <span className="font-display text-[34px] leading-none text-terracotta" aria-hidden>
                {String(i + 1).padStart(2, '0')}
              </span>
              <h3 className="mt-3 font-sans text-lg font-semibold tracking-normal text-ink">
                <span className="sr-only">Step {i + 1}: </span>
                {s.title}
              </h3>
              <p className="text-[15px] leading-relaxed text-ink-dim">{s.body}</p>
            </li>
          </Reveal>
        ))}
      </ol>
      <div className="mt-8">
        <RouteButton to="/how-it-works" variant="ghost">
          Every step of the run
          <ArrowRight size={16} />
        </RouteButton>
      </div>
    </Section>
  )
}

const ARENAS = ['Other markets', 'A product launch', 'An election or public question', 'A sports match'] as const

export function Arenas() {
  return (
    <Section id="arenas" eyebrow="Arenas" title="Bitcoin is where the crew sails first." className="pt-0 sm:pt-0">
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <li className="flex min-h-36 flex-col justify-between rounded-[18px] border-2 border-ink bg-terracotta p-6 text-paper">
          <span className="font-display text-2xl">Bitcoin</span>
          <span className="num text-xs">Live · daily</span>
        </li>
        {ARENAS.map((a) => (
          <li key={a} className="panel flex min-h-36 flex-col justify-between p-6">
            <span className="font-display text-2xl leading-snug text-ink">{a}</span>
            <span className="num text-xs text-ink-dim">Built for next</span>
          </li>
        ))}
      </ul>
      <p className="mt-6 text-base text-ink-dim">The core is arena-agnostic. Each new arena opens when it is built and tested.</p>
    </Section>
  )
}

export function ResearchTeaser() {
  return (
    <Section eyebrow="Research and method" title="We publish the versions that lost too.">
      <div className="grid gap-5 lg:grid-cols-3">
        {PAPERS.map((p, i) => (
          <Reveal key={p.id} delay={i * 0.06} className="h-full">
            <article className="panel flex h-full flex-col gap-3 p-6">
              <p className="num text-xs uppercase tracking-[0.08em] text-sea">
                {p.system} · {p.publishedOn}
              </p>
              <h3 className="text-[22px] leading-snug text-ink">{p.title}</h3>
              <p className="text-[15px] text-ink-dim">
                {p.headline[0].stat} · {p.headline[0].label}
              </p>
              <a
                href={p.pdfUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-auto inline-flex items-center gap-2 pt-2 font-semibold underline underline-offset-4 hover:text-terracotta"
              >
                <FileText size={16} />
                Read the paper (PDF)
              </a>
            </article>
          </Reveal>
        ))}
        <Reveal delay={0.12} className="h-full">
          <article className="panel flex h-full flex-col gap-3 p-6">
            <p className="num text-xs uppercase tracking-[0.08em] text-sea">Honesty rules</p>
            <ul className="flex flex-col gap-3">
              {HONESTY_RULES.slice(0, 3).map((r) => (
                <li key={r.id}>
                  <p className="font-semibold text-ink">{r.term}</p>
                  <p className="text-[15px] leading-relaxed text-ink-dim">{r.plain}</p>
                </li>
              ))}
            </ul>
            <Link to="/research" className="mt-auto inline-flex items-center gap-2 pt-2 font-semibold underline underline-offset-4 hover:text-terracotta">
              All research <ArrowRight size={16} />
            </Link>
          </article>
        </Reveal>
      </div>
    </Section>
  )
}
