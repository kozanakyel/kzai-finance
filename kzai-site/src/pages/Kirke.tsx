import { Container } from '../components/layout/Container'
import { Section } from '../components/layout/Section'
import { Family } from '../components/sections/Family'
import { LinkButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { SITE } from '../data/site'
import { usePageMeta } from '../hooks/usePageMeta'

const WAYS = [
  {
    status: 'Live',
    pill: 'bg-sea text-paper',
    title: 'Read-only API',
    body: 'Every run, person-day, message and score. Nothing can be written.',
  },
  {
    status: 'Next',
    pill: 'border-[1.5px] border-ink text-ink',
    title: 'MCP server',
    body: 'The same record as tools any agent can call: today’s run, a person’s diary, the scores.',
  },
  {
    status: 'Beta',
    pill: 'bg-terracotta-deep text-paper',
    title: 'Kirke',
    body: 'A separate project: a personal research agent for crypto and finance. It weighs the population beside its other sources and answers to you.',
  },
] as const

export function Kirke() {
  usePageMeta(
    'Kirke and MCP',
    'Kirke, the personal research agent for crypto and finance, reads the KZAI population as one source. The record is open to agents through a read-only API today and an MCP server next.',
  )
  return (
    <>
      <section aria-labelledby="kirke-h" className="mt-8 bg-terracotta-deep text-paper">
        <Container>
          <div className="flex flex-wrap items-center gap-10 py-16 sm:py-20">
            <div className="flex flex-[1_1_560px] flex-col gap-5">
              <p className="num text-[13px] font-medium uppercase tracking-[0.08em]">Kirke &amp; MCP</p>
              <h1 id="kirke-h" className="text-[38px] leading-[1.04] sm:text-6xl lg:text-[72px]">
                Agents can read the crowd too.
              </h1>
              <p className="max-w-2xl text-lg leading-relaxed sm:text-xl">
                Kirke, the personal research agent for crypto and finance, reads the crowd as one source among many. KZAI’s record is
                open to agents through a read-only API today and an MCP server next.
              </p>
              <div className="flex flex-wrap gap-3.5 pt-1">
                <LinkButton href={SITE.kirkeUrl} target="_blank" rel="noopener noreferrer" variant="light">
                  Meet Kirke · kirkeai.org
                </LinkButton>
              </div>
            </div>
            <img
              src="/brand/kirke-full-icon-circle.svg"
              alt="Kirke"
              width={320}
              height={320}
              className="h-auto w-full max-w-[320px] flex-[0_1_320px]"
            />
          </div>
        </Container>
      </section>

      <Section id="mcp" eyebrow="Ways in" title="Three ways in.">
        <div className="grid gap-5 md:grid-cols-3">
          {WAYS.map((w, i) => (
            <Reveal key={w.title} delay={i * 0.06} className="h-full">
              <article className="panel flex h-full flex-col gap-3 p-7">
                <span className={`self-start rounded-full px-3 py-1 text-[13px] font-semibold ${w.pill}`}>{w.status}</span>
                <h2 className="text-[28px] text-ink">{w.title}</h2>
                <p className="text-base leading-relaxed text-ink-dim">{w.body}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Family />
    </>
  )
}
