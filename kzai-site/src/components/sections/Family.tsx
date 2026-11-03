import type { ReactNode } from 'react'
import { SITE } from '../../data/site'
import { Section } from '../layout/Section'
import { Reveal } from '../ui/Reveal'

const MEMBERS = [
  {
    mark: '/brand/crew-full-icon-circle-sea.svg',
    tag: 'KZAI · agent population simulation · live',
    tagClass: 'text-sea',
    title: 'The ship and its people',
    body: 'On the voyage home the companions sail as one ship, yet each makes their own choices. KZAI is that population: agents with memories and habits who face a real arena every day. Bitcoin is the first.',
  },
  {
    mark: '/brand/kirke-full-icon-circle.svg',
    tag: 'Kirke · personal financial AI agent · beta',
    tagClass: 'text-terracotta-deep',
    title: 'The counsellor',
    body: 'Kirke counsels Odysseus and tells him where to look next. Kirke is a separate project, a personal financial AI agent; it reads KZAI’s record as one source among many.',
    href: SITE.kirkeUrl,
  },
  {
    mark: '/brand/tiresias-full-icon-circle.svg',
    tag: 'Tiresias · independent evaluator · next',
    tagClass: 'text-ink-dim',
    title: 'The seer',
    body: 'Kirke sends Odysseus to consult the seer Tiresias. Tiresias evaluates agents from the outside, KZAI’s population and Kirke included, so no one marks their own work.',
  },
] as const

function Layer({ children }: { children: ReactNode }) {
  return <div className="flex flex-wrap items-center justify-center gap-2.5">{children}</div>
}

function Down() {
  return <div aria-hidden className="mx-auto h-9 w-0.5 bg-ink" />
}

const chip = 'rounded-full border-[1.5px] border-ink px-4 py-1.5 text-sm'

/** The Odyssey family and how the pieces fit: KZAI is the population layer. */
export function Family() {
  return (
    <>
      <Section id="family" eyebrow="The family · from the Odyssey" title="A ship’s company, a counsellor and a seer.">
        <div className="grid gap-5 lg:grid-cols-3">
          {MEMBERS.map((m, i) => (
            <Reveal key={m.title} delay={i * 0.06} className="h-full">
              <article className="panel flex h-full flex-col gap-3.5 p-7">
                <img src={m.mark} alt="" width={88} height={88} className="size-22" />
                <p className={`num text-xs font-medium uppercase tracking-[0.08em] ${m.tagClass}`}>{m.tag}</p>
                <h3 className="text-[28px] text-ink">{m.title}</h3>
                <p className="text-base leading-relaxed text-ink-dim">{m.body}</p>
                {'href' in m && (
                  <a href={m.href} target="_blank" rel="noopener noreferrer" className="mt-auto pt-2 font-semibold text-ink underline underline-offset-4 hover:text-terracotta">
                    kirkeai.org
                  </a>
                )}
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="How the pieces fit"
        title="KZAI is the population layer. Everything else reads from it."
        className="pt-0 sm:pt-0"
      >
        <div className="max-w-5xl">
          <Layer>
            <span className="num mr-1 text-xs uppercase tracking-[0.08em] text-ink-dim">Arenas</span>
            <span className="rounded-full bg-terracotta-deep px-4 py-1.5 text-sm font-semibold text-paper">Bitcoin · live</span>
            <span className={chip}>Other markets · next</span>
            <span className={chip}>A product launch · next</span>
            <span className={chip}>A public question · next</span>
          </Layer>
          <Down />
          <div className="flex flex-wrap items-center gap-x-10 gap-y-5 rounded-[18px] bg-sea px-8 py-7 text-paper">
            <div className="flex flex-[1_1_280px] flex-col gap-1.5">
              <p className="num text-xs font-medium uppercase tracking-[0.08em] text-saffron">KZAI server · the population layer</p>
              <p className="font-display text-[26px] leading-snug">Agents live, read, decide and act here.</p>
            </div>
            <ul className="grid flex-[1_1_360px] grid-cols-1 gap-x-6 gap-y-2.5 text-[15px] sm:grid-cols-2">
              <li>People with memories and habits</li>
              <li>One run a day, after the close</li>
              <li>Code does the maths</li>
              <li>Append-only record, misses kept</li>
            </ul>
          </div>
          <Down />
          <Layer>
            <span className="rounded-full bg-ink px-5 py-2.5 text-[15px] font-semibold text-paper">Read-only API · live</span>
            <span className="rounded-full border-2 border-ink px-5 py-2 text-[15px] font-semibold">MCP server · next</span>
          </Layer>
          <Down />
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="flex items-center gap-3.5 rounded-[18px] border-2 border-ink px-5 py-4">
              <img src="/brand/kirke-full-icon-circle.svg" alt="" width={44} height={44} />
              <div><p className="font-semibold">Kirke</p><p className="text-sm text-ink-dim">separate project · personal financial AI agent</p></div>
            </div>
            <div className="flex items-center gap-3.5 rounded-[18px] border-2 border-ink px-5 py-4">
              <img src="/brand/tiresias-full-icon-circle.svg" alt="" width={44} height={44} />
              <div><p className="font-semibold">Tiresias</p><p className="text-sm text-ink-dim">evaluation · scores agents from outside</p></div>
            </div>
            <div className="flex items-center gap-3.5 rounded-[18px] border-2 border-dashed border-ink px-5 py-4">
              <span aria-hidden className="size-11 shrink-0 rounded-full border-2 border-dashed border-ink" />
              <div><p className="font-semibold">Your agent</p><p className="text-sm text-ink-dim">researchers and builders</p></div>
            </div>
          </div>
          <p className="mt-8 max-w-3xl text-base leading-relaxed text-ink-dim">
            KZAI stays a research layer: it publishes what a simulated population did and how it scored. Projects built
            on it, Kirke among them, are separate and speak for themselves.
          </p>
        </div>
      </Section>
    </>
  )
}
