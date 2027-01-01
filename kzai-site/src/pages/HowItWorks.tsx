import type { ReactNode } from 'react'
import { ArrowRight, ChevronDown } from 'lucide-react'
import { Container } from '../components/layout/Container'
import { Section } from '../components/layout/Section'
import { LinkButton, RouteButton } from '../components/ui/Button'
import { Questions } from '../components/ui/Questions'
import { Reveal } from '../components/ui/Reveal'
import { StudyLink } from '../components/ui/StudyLink'
import { DayRing, FeedNetwork, PersonLayers, WorldsVenn } from '../components/diagrams/HowItWorksArt'
import {
  DAY_STEPS,
  DOMAIN_HEX,
  DOMAIN_LABEL,
  FEED_KINDS,
  MONEY_LAYERS,
  PAPER_LANES,
  PAPER_READERS,
  PAPER_RULES,
  PERSON_HOLDS,
  QUESTIONS,
  RECORD_STEPS,
  WRITTEN_LIFE,
  type Domain,
} from '../data/howItWorks'
import { ENGINEERING_RULES } from '../data/technology'
import { usePageMeta } from '../hooks/usePageMeta'

const JUMP = [
  ['record', 'In short'],
  ['worlds', 'Three worlds'],
  ['day', 'A day'],
  ['person', 'A person'],
  ['feed', 'The feed'],
  ['paper', 'The paper'],
  ['money', 'The money'],
  ['rules', 'The rules'],
  ['questions', 'Questions'],
] as const

/** A text column beside an illustration; they stack on a phone. */
function Pair({ art, children, artFirst = true }: { art: ReactNode; children: ReactNode; artFirst?: boolean }) {
  return (
    <div className="flex flex-wrap items-center gap-10">
      <div className={`min-w-0 flex-[1_1_420px] ${artFirst ? '' : 'lg:order-2'}`}>{art}</div>
      <div className="flex min-w-0 flex-[1_1_420px] flex-col gap-5">{children}</div>
    </div>
  )
}

function Rule({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5 border-l-[3px] border-olive pl-4">
      <p className="num text-xs font-semibold uppercase tracking-[0.06em] text-ink">{term}</p>
      <p className="text-[15px] leading-relaxed text-ink-soft">{children}</p>
    </div>
  )
}

function Dot({ domain }: { domain: Domain }) {
  return <span className="inline-block size-3.5 shrink-0 rounded-full" style={{ background: DOMAIN_HEX[domain] }} aria-hidden />
}

const ruleText = (id: string) => ENGINEERING_RULES.find((r) => r.id === id)

export function HowItWorks() {
  usePageMeta(
    'How it works',
    'One day in the KZAI simulation: named people with wallets read the day’s paper, talk to each other and place one order each; a ledger does the rest and no model votes.',
  )

  return (
    <>
      {/* header */}
      <section>
        <Container>
          <div className="flex max-w-4xl flex-col gap-6 py-14 sm:py-20">
            <p className="eyebrow">How it works</p>
            <h1 className="text-[38px] leading-[1.04] text-ink sm:text-6xl lg:text-[76px]">One day in the simulation.</h1>
            <p className="max-w-3xl text-lg leading-relaxed text-ink-soft sm:text-xl">
              Named people with wallets read the day’s paper, talk to each other and place one order each. A ledger does the
              rest; no model votes. This is the whole day, from the paper to the verdict.
            </p>
            <nav aria-label="On this page" className="flex flex-wrap gap-2 pt-1">
              {JUMP.map(([id, label]) => (
                <a
                  key={id}
                  href={`#${id}`}
                  className="num inline-flex min-h-11 items-center rounded-full border-2 border-ink px-4 text-[12.5px] uppercase tracking-[0.04em] text-ink transition-colors hover:bg-ink hover:text-paper"
                >
                  {label}
                </a>
              ))}
            </nav>
          </div>
        </Container>
      </section>

      {/* the day in five lines */}
      <Section id="record" eyebrow="In short" title="How a day becomes a record" className="border-t border-hair">
        <ol className="m-0 grid list-none gap-x-8 gap-y-6 p-0 sm:grid-cols-2 lg:grid-cols-5">
          {RECORD_STEPS.map(([title, plain], i) => (
            <Reveal as="li" key={title} delay={i * 0.05} className="flex flex-col gap-2 border-t border-hair pt-4">
              <span className="label-caps text-sea">#0{i + 1}</span>
              <h3 className="m-0 text-[23px] leading-[1.2]">{title}</h3>
              <p className="m-0 text-[15px] leading-relaxed text-ink-soft">{plain}</p>
            </Reveal>
          ))}
        </ol>
        <LinkButton href="#day" variant="ghost" className="mt-8">The whole method ↓</LinkButton>
      </Section>

      {/* three worlds */}
      <Section id="worlds" eyebrow="Three worlds" title="Three worlds meet in one day." className="border-t border-hair">
        <Reveal>
          <Pair art={<WorldsVenn />}>
            <p className="text-lg leading-relaxed text-ink">
              <b>People</b> are who they are and what they say. The <b>market</b> is any coin, its prices and the day’s paper.{' '}
              <b>Money</b> is wallets, the ledger and the verdict.
            </p>
            <p className="text-lg leading-relaxed text-ink-soft">
              A crowd day is where all three overlap: people read the market, turn what they read into orders, and the orders
              fill at the real close.
            </p>
          </Pair>
        </Reveal>
      </Section>

      {/* a day */}
      <Section
        id="day"
        eyebrow="A day"
        title="Twelve steps, every day."
        lede="The run starts for the day that just ended, never during it. Tomorrow starts from what was stored."
        className="border-t border-hair"
      >
        <Reveal>
          <Pair
            art={
              <>
                <DayRing />
                <div className="mt-2 flex flex-wrap justify-center gap-x-4 gap-y-2">
                  {(Object.keys(DOMAIN_LABEL) as Domain[]).map((d) => (
                    <span key={d} className="inline-flex items-center gap-1.5 text-[13px] text-ink-soft">
                      <span className="inline-block size-2.5 rounded-full" style={{ background: DOMAIN_HEX[d] }} />
                      {DOMAIN_LABEL[d]}
                    </span>
                  ))}
                </div>
              </>
            }
          >
            <ol>
              {DAY_STEPS.map((s, i) => (
                <li key={s.label} className="grid grid-cols-[28px_minmax(0,1fr)] items-baseline gap-2.5 border-b border-hair py-2">
                  <span className="num text-xs font-semibold text-signature">{String(i + 1).padStart(2, '0')}</span>
                  <span className="text-[15px] leading-snug">
                    <b>{s.label}</b> · <span className="text-ink-soft">{s.plain}</span>
                  </span>
                </li>
              ))}
            </ol>
          </Pair>
        </Reveal>
      </Section>

      {/* a person */}
      <Section
        id="person"
        eyebrow="A person"
        title="A person is a folder."
        lede="Shared on the outside, personal at the centre: six prompt layers, and around them what the person holds."
        className="border-t border-hair"
      >
        <Reveal>
          <Pair art={<PersonLayers />}>
            <div className="flex flex-col gap-4">
              {PERSON_HOLDS.map((h) => (
                <div key={h.title} className="flex items-center gap-3.5">
                  <Dot domain={h.domain} />
                  <div>
                    <p className="text-[15px] font-semibold">{h.title}</p>
                    <p className="text-sm text-ink-soft">{h.plain}</p>
                  </div>
                </div>
              ))}
            </div>
            <div className="panel flex flex-col gap-3 p-5">
              <p className="num text-[11.5px] uppercase tracking-[0.08em] text-signature">A written life</p>
              <div className="flex flex-wrap gap-4">
                {WRITTEN_LIFE.map((f) => (
                  <div key={f.file} className="flex min-w-0 flex-[1_1_220px] flex-col gap-1">
                    <p className="num text-[13px] font-semibold">{f.file}</p>
                    <p className="text-sm leading-relaxed text-ink-soft">{f.plain}</p>
                  </div>
                ))}
              </div>
              <p className="text-sm leading-relaxed">Both enter the person’s prompt every day, in full. Nothing in them moves money.</p>
              <StudyLink id="v41" at="#biography-and-context">How much of a choice comes from the written life</StudyLink>
            </div>
          </Pair>
        </Reveal>
        <Reveal>
          <div className="mt-10 grid gap-6 md:grid-cols-2">
            {(['reflexes-first', 'grounded'] as const).map((id) => {
              const r = ruleText(id)
              return r ? (
                <Rule key={id} term={r.term}>
                  {r.plain}
                </Rule>
              ) : null
            })}
          </div>
          <div className="mt-6">
            <StudyLink id="v4" at="#stops-explain-the-sign-of-all-five-sales">What standing stops did in the sell-off</StudyLink>
          </div>
        </Reveal>
      </Section>

      {/* the feed and the society */}
      <Section
        id="feed"
        eyebrow="The feed & the society"
        title="Words travel. Money doesn’t."
        lede="Early movers post first; friends message; groups talk after the close."
        className="border-t border-hair"
      >
        <Reveal>
          <Pair art={<FeedNetwork />}>
            <div className="flex flex-col gap-3.5">
              {FEED_KINDS.map((k) => (
                <div key={k.id} className="flex items-center gap-3.5">
                  <FeedSwatch kind={k.id} />
                  <div>
                    <p className="text-[15px] font-semibold">{k.title}</p>
                    <p className="text-sm text-ink-soft">{k.plain}</p>
                  </div>
                </div>
              ))}
            </div>
            <div className="flex flex-col items-start gap-1.5">
              <StudyLink id="v41" at="#finding">What changed for readers when one trader’s posts were hidden</StudyLink>
              <StudyLink id="v3" at="#sec-follows">How people came to follow each other</StudyLink>
            </div>
          </Pair>
        </Reveal>
      </Section>

      {/* the paper */}
      <Section
        id="paper"
        eyebrow="The paper"
        title="Two editions, one paper."
        lede="The global edition is written once a day and shared by every coin; each coin’s desk adds its own four pages. A reader always gets one paper, and reads only their own pages of it."
        className="border-t border-hair"
      >
        <div className="flex flex-col gap-5">
          {PAPER_LANES.map((lane) => (
            <Reveal key={lane.id}>
              <div className={`flex flex-col gap-3 rounded-2xl border-2 bg-panel p-4 sm:p-5 ${lane.tone === 'sea' ? 'border-sea' : 'border-terracotta-deep'}`}>
                <p className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1">
                  <span className="font-display text-2xl font-light">{lane.title}</span>
                  <span className="num text-xs text-ink-soft">{lane.when}</span>
                </p>
                <ol className="flex flex-wrap items-stretch gap-2.5">
                  {lane.steps.map((s, i) => (
                    <li key={s.title} className="flex min-w-0 flex-[1_1_180px] items-stretch gap-2.5">
                      {i > 0 && (
                        <span aria-hidden className="num self-center text-lg text-ink-faint">
                          →
                        </span>
                      )}
                      <div className={`flex flex-1 flex-col gap-1 rounded-xl border-[1.5px] bg-bg px-3.5 py-3 ${lane.tone === 'sea' ? 'border-sea' : 'border-terracotta-deep'}`}>
                        <span className="text-[14.5px] font-semibold">{s.title}</span>
                        <span className="text-[13px] leading-snug text-ink-soft">{s.plain}</span>
                      </div>
                    </li>
                  ))}
                </ol>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="num text-[11.5px] uppercase tracking-[0.06em] text-ink-faint">sections →</span>
                  {lane.sections.map((s) => (
                    <span key={s} className={`num whitespace-nowrap rounded-full px-2.5 py-1 text-xs text-paper ${lane.tone === 'sea' ? 'bg-sea' : 'bg-terracotta-deep'}`}>
                      {s}
                    </span>
                  ))}
                </div>
              </div>
            </Reveal>
          ))}
          <Reveal>
            <ol className="flex flex-wrap items-stretch gap-2.5">
              {PAPER_READERS.map((s, i) => (
                <li key={s.title} className="flex min-w-0 flex-[1_1_200px] items-stretch gap-2.5">
                  {i > 0 && (
                    <span aria-hidden className="num self-center text-lg text-ink-faint">
                      →
                    </span>
                  )}
                  <div className="flex flex-1 flex-col gap-1 rounded-xl border-[1.5px] border-ink bg-panel px-3.5 py-3">
                    <span className="text-[14.5px] font-semibold">{s.title}</span>
                    <span className="text-[13px] leading-snug text-ink-soft">{s.plain}</span>
                  </div>
                </li>
              ))}
            </ol>
          </Reveal>
          <Reveal>
            <div className="flex flex-wrap items-center gap-3.5 rounded-2xl border-2 border-dashed border-saffron bg-panel px-5 py-4">
              <span className="num text-[11.5px] font-semibold uppercase tracking-[0.06em]">After the paper is frozen</span>
              <span className="flex-[1_1_380px] text-[15px] leading-relaxed">
                <b>Headlines and decks</b> are written from each section’s text only, checked against it, and stored for this site.
                No reader ever sees them.
              </span>
            </div>
          </Reveal>
          <Reveal>
            <div className="flex flex-wrap items-start gap-6">
              <ul className="flex-[1_1_460px] list-disc space-y-1.5 pl-5 text-[15px] leading-relaxed">
                {PAPER_RULES.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
              <RouteButton to="/newspaper">
                Read today’s paper
                <ArrowRight size={16} />
              </RouteButton>
            </div>
            <div className="mt-6">
              <StudyLink id="v3" at="#sec-newspaper">Why the paper is no longer written around one coin</StudyLink>
            </div>
          </Reveal>
        </div>
      </Section>

      {/* the money */}
      <Section id="money" eyebrow="The money" title="Money stacks up to one verdict." className="border-t border-hair">
        <Reveal>
          <Pair art={<MoneyStack />}>
            <p className="text-lg leading-relaxed text-ink-soft">
              Each person’s wallet, reflexes and limits feed one ledger. The ledger’s fills add up to the crowd’s flows and the
              market maker’s book, and the flows to a single verdict.
            </p>
            {(() => {
              const r = ruleText('no-vote')
              return r ? <Rule term={r.term}>{r.plain}</Rule> : null
            })()}
            <div className="flex flex-col items-start gap-1.5">
              <StudyLink id="v4" at="#how-the-ledger-forms-a-verdict">How the ledger forms a verdict</StudyLink>
              <StudyLink id="v1" at="#section-6">Why six voting models failed</StudyLink>
            </div>
          </Pair>
        </Reveal>
      </Section>

      {/* the rules */}
      <Section
        id="rules"
        eyebrow="The rules"
        title="The constraints that keep it honest."
        lede="Each rule exists for the same reason: a system that grades itself in public cannot afford a single place where a result could be nudged."
        className="border-t border-hair"
      >
        <div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {ENGINEERING_RULES.map((r, i) => (
              <Reveal key={r.id} delay={i * 0.04} className="h-full">
                <details className="group h-full rounded-2xl border border-hair p-5 open:border-ink">
                  <summary className="flex cursor-pointer list-none flex-col gap-1.5">
                    <span className="num text-[12.5px] font-semibold uppercase tracking-[0.05em] text-ink">{r.term}</span>
                    <span className="text-[14.5px] leading-relaxed text-ink-soft">{r.short}</span>
                    <span className="num inline-flex items-center gap-1 text-[11.5px] text-signature">
                      <span className="group-open:hidden">read the full rule</span>
                      <span className="hidden group-open:inline">close</span>
                      <ChevronDown size={13} className="transition-transform group-open:rotate-180" />
                    </span>
                  </summary>
                  <p className="mt-3 border-t border-hair pt-3 text-sm leading-relaxed text-ink">{r.plain}</p>
                </details>
              </Reveal>
            ))}
          </div>
        </div>
        <div className="mt-6">
          <StudyLink id="v2" at="#sec-agency-audit">The audit that matched 611 of 611 decisions to the old rules</StudyLink>
        </div>
        <div className="mt-10 flex flex-wrap items-center gap-3">
          <RouteButton to="/today" variant="ghost">
            See it feed a day
            <ArrowRight size={15} />
          </RouteButton>
          <RouteButton to="/research" variant="ghost">
            Why it is built this way
            <ArrowRight size={15} />
          </RouteButton>
          <RouteButton to="/kirke" variant="ghost">
            Build on it: API &amp; MCP
            <ArrowRight size={15} />
          </RouteButton>
        </div>
      </Section>

      {/* first questions */}
      <Section id="questions" eyebrow="Questions" title="Questions you might have." className="border-t border-hair">
        <Questions items={QUESTIONS} />
      </Section>
    </>
  )
}

function FeedSwatch({ kind }: { kind: (typeof FEED_KINDS)[number]['id'] }) {
  if (kind === 'post')
    return (
      <svg width="34" height="10" aria-hidden className="shrink-0">
        <line x1="0" y1="5" x2="34" y2="5" stroke="#111111" strokeWidth="1.6" />
      </svg>
    )
  if (kind === 'dm')
    return (
      <svg width="34" height="10" aria-hidden className="shrink-0">
        <line x1="0" y1="5" x2="34" y2="5" stroke="#a8441f" strokeWidth="2" strokeDasharray="5 4" />
      </svg>
    )
  if (kind === 'group') return <span aria-hidden className="inline-block h-3.5 w-[34px] shrink-0 rounded-full bg-clay/50" />
  return (
    <span aria-hidden className="num w-[34px] shrink-0 text-center text-[13px] font-semibold text-olive">
      $ ✕
    </span>
  )
}

function MoneyStack() {
  const shades = ['#4f5328', '#5c602e', '#6e7238', '#7f8446', '#91955a', '#a3a670', '#b5b887']
  const row = (i: number) => {
    const l = MONEY_LAYERS[i]
    return (
      <div key={l.title} className="grid grid-cols-2 items-center gap-4">
        <div className="flex justify-center">
          <div className="h-[34px] rounded-md shadow-[0_6px_0_rgba(23,18,14,0.18)]" style={{ width: `${28 + i * 12}%`, background: shades[i] }} />
        </div>
        <div className="flex flex-col">
          <span className="text-[15.5px] font-semibold">{l.title}</span>
          <span className="text-[13.5px] text-ink-soft">{l.plain}</span>
        </div>
      </div>
    )
  }
  const crowd = MONEY_LAYERS.map((l, i) => (l.group === 'crowd' ? i : -1)).filter((i) => i >= 0)
  const person = MONEY_LAYERS.map((l, i) => (l.group === 'person' ? i : -1)).filter((i) => i >= 0)
  return (
    <div className="flex flex-col gap-2.5" role="img" aria-label={`Money, top down: ${MONEY_LAYERS.map((l) => l.title).join(', ')}. The crowd's layers rest on each person's.`}>
      <span className="num text-[11px] uppercase tracking-[0.08em] text-ink-faint">the crowd</span>
      {crowd.map(row)}
      <span className="num pt-1.5 text-[11px] uppercase tracking-[0.08em] text-ink-faint">each person</span>
      {person.map(row)}
    </div>
  )
}
