import type { ReactNode } from 'react'
import { ArrowRight, ChevronDown } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Container } from '../components/layout/Container'
import { Section } from '../components/layout/Section'
import { RouteButton } from '../components/ui/Button'
import { Loading } from '../components/ui/DataState'
import { Reveal } from '../components/ui/Reveal'
import { DayRing, FeedNetwork, PersonLayers, WorldsVenn } from '../components/diagrams/HowItWorksArt'
import { PipelineFlow } from '../components/diagrams/PipelineFlow'
import {
  CODE_LAYERS,
  DAY_STEPS,
  DOMAIN_HEX,
  DOMAIN_LABEL,
  FEED_KINDS,
  MONEY_LAYERS,
  PAPER_LANES,
  PAPER_READERS,
  PAPER_RULES,
  PERSON_HOLDS,
  WRITTEN_LIFE,
  type Domain,
} from '../data/howItWorks'
import { ENGINEERING_RULES } from '../data/technology'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdLatest, People } from '../lib/api'
import { SYMBOL } from '../lib/api'

const JUMP = [
  ['worlds', 'Three worlds'],
  ['day', 'A day'],
  ['person', 'A person'],
  ['feed', 'The feed'],
  ['paper', 'The paper'],
  ['money', 'The money'],
  ['rules', 'The rules'],
  ['builders', 'For builders'],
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
      <p className="text-[15px] leading-relaxed text-ink-dim">{children}</p>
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
  const people = useApi<People>(`/crowd/people/${SYMBOL}`)
  const latest = useApi<CrowdLatest>(`/crowd/latest/${SYMBOL}`)

  return (
    <>
      {/* header */}
      <section>
        <Container>
          <div className="flex max-w-4xl flex-col gap-6 py-14 sm:py-20">
            <p className="eyebrow">How it works</p>
            <h1 className="text-[38px] leading-[1.04] text-ink sm:text-6xl lg:text-[76px]">One day in the simulation.</h1>
            <p className="max-w-3xl text-lg leading-relaxed text-ink-dim sm:text-xl">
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

      {/* three worlds */}
      <Section id="worlds" eyebrow="Three worlds" title="Three worlds meet in one day." className="border-t border-line">
        <Reveal>
          <Pair art={<WorldsVenn />}>
            <p className="text-lg leading-relaxed text-ink">
              <b>People</b> are who they are and what they say. The <b>market</b> is any coin, its prices and the day’s paper.{' '}
              <b>Money</b> is wallets, the ledger and the verdict.
            </p>
            <p className="text-lg leading-relaxed text-ink-dim">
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
        className="border-t border-line"
      >
        <Reveal>
          <Pair
            art={
              <>
                <DayRing />
                <div className="mt-2 flex flex-wrap justify-center gap-x-4 gap-y-2">
                  {(Object.keys(DOMAIN_LABEL) as Domain[]).map((d) => (
                    <span key={d} className="inline-flex items-center gap-1.5 text-[13px] text-ink-dim">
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
                <li key={s.label} className="grid grid-cols-[28px_minmax(0,1fr)] items-baseline gap-2.5 border-b border-line py-2">
                  <span className="num text-xs font-semibold text-signature">{String(i + 1).padStart(2, '0')}</span>
                  <span className="text-[15px] leading-snug">
                    <b>{s.label}</b> · <span className="text-ink-dim">{s.plain}</span>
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
        className="border-t border-line"
      >
        <Reveal>
          <Pair art={<PersonLayers />}>
            <div className="flex flex-col gap-4">
              {PERSON_HOLDS.map((h) => (
                <div key={h.title} className="flex items-center gap-3.5">
                  <Dot domain={h.domain} />
                  <div>
                    <p className="text-[15px] font-semibold">{h.title}</p>
                    <p className="text-sm text-ink-dim">{h.plain}</p>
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
                    <p className="text-sm leading-relaxed text-ink-dim">{f.plain}</p>
                  </div>
                ))}
              </div>
              <p className="text-sm leading-relaxed">Both enter the person’s prompt every day, in full. Nothing in them moves money.</p>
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
        </Reveal>
      </Section>

      {/* the feed and the society */}
      <Section
        id="feed"
        eyebrow="The feed & the society"
        title="Words travel. Money doesn’t."
        lede="Early movers post first; friends message; groups talk after the close. What happens to several people at once becomes something the whole crowd remembers."
        className="border-t border-line"
      >
        <Reveal>
          <Pair art={<FeedNetwork />}>
            <div className="flex flex-col gap-3.5">
              {FEED_KINDS.map((k) => (
                <div key={k.id} className="flex items-center gap-3.5">
                  <FeedSwatch kind={k.id} />
                  <div>
                    <p className="text-[15px] font-semibold">{k.title}</p>
                    <p className="text-sm text-ink-dim">{k.plain}</p>
                  </div>
                </div>
              ))}
            </div>
            <div className="panel flex flex-col gap-3 p-5">
              <p className="num text-[11.5px] uppercase tracking-[0.08em] text-signature">What the crowd remembers</p>
              <p className="text-[15px] leading-relaxed">
                A day becomes an <b>event</b> when at least three people fall into the same pattern, or two bought the day before
                and sold lower. On a month’s last day the month is written up. Everyone reads the last 30 days of events and
                every month before. Nothing is deleted.
              </p>
              <NewestEvent latest={latest.status === 'ok' ? latest.data : null} loading={latest.status === 'loading'} />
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
        className="border-t border-line"
      >
        <div className="flex flex-col gap-5">
          {PAPER_LANES.map((lane) => (
            <Reveal key={lane.id}>
              <div className={`flex flex-col gap-3 rounded-2xl border-2 bg-panel p-4 sm:p-5 ${lane.tone === 'sea' ? 'border-sea' : 'border-terracotta-deep'}`}>
                <p className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1">
                  <span className="font-display text-2xl font-semibold">{lane.title}</span>
                  <span className="num text-xs text-ink-dim">{lane.when}</span>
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
                        <span className="text-[13px] leading-snug text-ink-dim">{s.plain}</span>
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
                    <span className="text-[13px] leading-snug text-ink-dim">{s.plain}</span>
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
          </Reveal>
        </div>
      </Section>

      {/* the money */}
      <Section id="money" eyebrow="The money" title="Money stacks up to one verdict." className="border-t border-line">
        <Reveal>
          <Pair art={<MoneyStack />}>
            <p className="text-lg leading-relaxed text-ink-dim">
              Each person’s wallet, reflexes and limits feed one ledger. The ledger’s fills add up to the crowd’s flows, the market
              maker’s book and the payoff matrix, and those to a single verdict.
            </p>
            {(() => {
              const r = ruleText('no-vote')
              return r ? <Rule term={r.term}>{r.plain}</Rule> : null
            })()}
          </Pair>
        </Reveal>
      </Section>

      {/* the rules */}
      <Section
        id="rules"
        eyebrow="The rules"
        title="The constraints that keep it honest."
        lede="Each rule exists for the same reason: a system that grades itself in public cannot afford a single place where a result could be nudged."
        className="border-t border-line"
      >
        <div className="flex flex-wrap items-start gap-10">
          <div className="grid min-w-0 flex-[2_1_560px] gap-3 sm:grid-cols-2">
            {ENGINEERING_RULES.map((r, i) => (
              <Reveal key={r.id} delay={i * 0.04} className="h-full">
                <details className="group h-full rounded-2xl border-[1.5px] border-line bg-panel p-5 open:border-ink">
                  <summary className="flex cursor-pointer list-none flex-col gap-1.5">
                    <span className="num text-[12.5px] font-semibold uppercase tracking-[0.05em] text-ink">{r.term}</span>
                    <span className="text-[14.5px] leading-relaxed text-ink-dim">{r.short}</span>
                    <span className="num inline-flex items-center gap-1 text-[11.5px] text-signature">
                      <span className="group-open:hidden">read the full rule</span>
                      <span className="hidden group-open:inline">close</span>
                      <ChevronDown size={13} className="transition-transform group-open:rotate-180" />
                    </span>
                  </summary>
                  <p className="mt-3 border-t border-line pt-3 text-sm leading-relaxed text-ink">{r.plain}</p>
                </details>
              </Reveal>
            ))}
          </div>
          <Reveal className="min-w-0 flex-[1_1_320px]">
            <CodeLayers />
          </Reveal>
        </div>
      </Section>

      {/* for builders */}
      <Section id="builders" eyebrow="For builders" className="border-t border-line">
        <Reveal>
          <details className="group overflow-hidden rounded-2xl border-2 border-ink">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 bg-panel px-5 py-4 sm:px-6">
              <span className="font-display text-2xl font-semibold">Every step of one daily run</span>
              <ChevronDown size={20} className="shrink-0 transition-transform group-open:rotate-180" aria-hidden />
            </summary>
            <div className="border-t border-line p-4 sm:p-7">
              <p className="max-w-4xl text-[15px] leading-relaxed text-ink-dim">
                The whole chain: prices, the paper and sentiment feed a wake step that marks wallets, fires reflexes and decides who
                looks; the early movers decide and post; everyone else awake reads them and decides with their read-only tools and a
                validator; the ledger fills; aggregation computes the flows, the book and the payoff matrix; the verdict is arithmetic
                with belief beside it; the analyst note explains afterwards; and after the close the groups, the Sunday reflection
                and the checklist audit write what tomorrow starts from — one way, never back.
              </p>
              <div className="mt-6 overflow-x-auto">
                <div className="min-w-[1040px]">
                  <PipelineFlow people={people.status === 'ok' ? people.data.people : undefined} />
                </div>
              </div>
              <p className="num mt-3 text-center text-xs text-ink-faint">
                Terracotta LLM tags mark where a language model is called: the two rounds of judgement, the evening groups and the
                Sunday reflection (words only), and the analyst note. Sea MATH tags mark deterministic stages — the same stored inputs
                always give the same numbers, so a stored day replays at $0 and never searches the web again. Dashed lines are
                tomorrow. The dots are the live population, one per person.
              </p>
            </div>
          </details>
        </Reveal>
        <div className="mt-6 flex flex-wrap items-center gap-3">
          <span className="num rounded-full bg-sea px-3 py-1.5 text-xs text-paper">Read-only API today</span>
          <span className="num rounded-full bg-terracotta-deep px-3 py-1.5 text-xs text-paper">MCP server next</span>
          <Link to="/kirke" className="num inline-flex min-h-11 items-center px-2 text-xs text-ink hover:text-terracotta">
            API &amp; MCP →
          </Link>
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
        </div>
      </Section>
    </>
  )
}

function FeedSwatch({ kind }: { kind: (typeof FEED_KINDS)[number]['id'] }) {
  if (kind === 'post')
    return (
      <svg width="34" height="10" aria-hidden className="shrink-0">
        <line x1="0" y1="5" x2="34" y2="5" stroke="#17120e" strokeWidth="1.6" />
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

/** The newest stored day's own memory, if anything happened to several people at once. */
function NewestEvent({ latest, loading }: { latest: CrowdLatest | null; loading: boolean }) {
  if (loading) return <Loading lines={2} />
  if (!latest) return null
  const memory = latest.run.payload.society_memory
  const events = Array.isArray(memory)
    ? memory.filter((m): m is { kind: string; text: string } => !!m && typeof m === 'object' && 'text' in m && typeof (m as { text: unknown }).text === 'string')
    : []
  const date = latest.run.simulation_date
  return (
    <div className="flex flex-col gap-1 rounded-xl border border-dashed border-terracotta-deep bg-bg px-4 py-3">
      <p className="num text-[11px] uppercase tracking-wider text-ink-faint">
        {events.length ? `${events[events.length - 1].kind} · ${date} · from the record` : `${date} · from the record`}
      </p>
      <p className="font-display text-[17px] leading-snug">
        {events.length ? events[events.length - 1].text : 'Nothing happened to three people at once on the newest day, so the crowd remembers nothing new from it.'}
      </p>
    </div>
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
          <span className="text-[13.5px] text-ink-dim">{l.plain}</span>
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

function CodeLayers() {
  const top = CODE_LAYERS.filter((l) => !l.side && l.name !== 'app/infra')
  const side = CODE_LAYERS.filter((l) => l.side)
  const infra = CODE_LAYERS.find((l) => l.name === 'app/infra')
  const box = (l: (typeof CODE_LAYERS)[number], bg: string) => (
    <div key={l.name} className="rounded-[10px] border-[1.5px] border-ink px-3.5 py-2.5" style={{ background: bg }}>
      <span className="num text-[13px] font-semibold">{l.name}</span>
      <br />
      <span className="text-[13px] text-ink-dim">{l.plain}</span>
    </div>
  )
  const tops = ['#e9dfcb', '#f1dfb2', '#ecd3bf', '#ead0c2']
  return (
    <div className="flex flex-col gap-2">
      <p className="num text-[11px] uppercase tracking-[0.08em] text-ink-faint">The code, top down</p>
      {top.map((l, i) => box(l, tops[i]))}
      <div className="grid grid-cols-2 gap-2">{side.map((l, i) => box(l, i === 0 ? '#e3e4cf' : '#d5dee2'))}</div>
      {infra && box(infra, '#e9dfcb')}
      <p className="num text-xs leading-relaxed text-ink-faint">Imports only go down; a test fails the build when one points the wrong way.</p>
    </div>
  )
}
