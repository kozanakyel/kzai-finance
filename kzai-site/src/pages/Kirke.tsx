import { useState, type ReactNode } from 'react'
import { Minus, Plus } from 'lucide-react'
import { Container } from '../components/layout/Container'
import { Section } from '../components/layout/Section'
import { LinkButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { dayLine } from '../components/today/DayLine'
import { SITE } from '../data/site'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import type { CrowdDay, CrowdLatest, CrowdRecord, Newspaper, People, Scorecard } from '../lib/api'
import { NEWSPAPER_SECTIONS, SYMBOL } from '../lib/api'
import { pctSigned, usdSigned } from '../lib/format'
import { citationsBySection, quoters, splitSection } from '../lib/newspaper'

/*
 * Kirke & MCP: what an agent can read from KZAI, the ways in, and where
 * Kirke stands. The record is read-only; nothing about any one person's
 * life, rules or words is offered to agents.
 */

const mail = (subject: string) => `mailto:${SITE.contactEmail}?subject=${encodeURIComponent(subject)}`

const KIRKE_MARK = '/brand/kirke-medallion.svg'
const TIRESIAS_MARK = '/brand/tiresias-medallion.svg'
const CREW_MARK = '/brand/kzai-medallion.svg'

const FAMILY = [
  { name: 'KZAI', role: 'The research lab', status: 'live', body: 'The population layer. Live in three arenas: Bitcoin, Ethereum and Starknet.', mark: CREW_MARK },
  { name: 'Kirke', role: 'The research publication', status: 'live', body: 'Real markets. Simulated investors. Behavioural finance. Kirke studies real market data beside KZAI’s simulated investors and publishes Kirke Weekly, a behavioural finance research letter. No investment advice.', mark: KIRKE_MARK, href: `${SITE.kirkeUrl}/weekly` },
  { name: 'Tiresias', role: 'The seer', status: 'next', body: 'An independent evaluator that scores agents from outside, so no one marks their own work.', mark: TIRESIAS_MARK },
] as const

/** Every mention that names Kirke as a place leads to its own site, in a new tab. */
const KirkeLink = ({ children, className = 'underline underline-offset-4' }: { children: ReactNode; className?: string }) => (
  <a href={SITE.kirkeUrl} target="_blank" rel="noopener noreferrer" className={className}>{children}</a>
)

function Status({ children, tone }: { children: ReactNode; tone: 'live' | 'next' | 'rebuild' }) {
  const cls = tone === 'live' ? 'bg-sea text-paper' : tone === 'next' ? 'bg-saffron text-ink' : 'bg-ink text-paper'
  return <span className={`num shrink-0 rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold tracking-[0.04em] ${cls}`}>{children}</span>
}

function Sample({ children }: { children: ReactNode }) {
  return (
    <div className="mt-auto flex flex-col gap-1.5 rounded-none border border-dashed border-hair bg-bg px-3.5 py-3">
      <span className="num text-[10px] uppercase tracking-[0.08em] text-ink-faint">yesterday, as an agent reads it</span>
      {children}
    </div>
  )
}

function ReadCard({ title, body, children }: { title: string; body: string; children?: ReactNode }) {
  return (
    <div className="flex h-full min-w-0 flex-col gap-2.5 rounded-none border border-hair p-5">
      <span className="font-display text-[21px] font-light text-ink">{title}</span>
      <span className="text-sm leading-relaxed text-ink-soft">{body}</span>
      {children}
    </div>
  )
}

const MCP_URL = 'https://mcp.kzai.org/mcp'
const SKILL_URL = '/skills/kzai/SKILL.md'

const TOOLS = [
  ['crowd_coins', 'The three arenas, Bitcoin, Ethereum and Starknet: each one’s newest day and verdict.'],
  ['crowd_today', 'The newest day: verdict, said vs did, flows and orders by temperament.'],
  ['crowd_day(date)', 'Any stored day, the same shape, with how its call turned out.'],
  ['crowd_calendar', 'Every stored day in one line: live or replay, close, verdict, outcome.'],
  ['crowd_record', 'Every call and how it turned out, the crowd’s money against holding.'],
  ['crowd_newspaper(date)', 'The paper the crowd read that day, section by section.'],
  ['crowd_population', 'How the crowd is made up, by temperament.'],
] as const

const TOOLS_NOTE =
  'Every tool takes coin: bitcoin (the default), ethereum or starknet. crowd_calendar and crowd_record return the last 90 days unless you pass from and to.'

const CLAUDE_CODE = `claude mcp add --transport http kzai ${MCP_URL}`

const SNIPPET = `{
  "mcpServers": {
    "kzai": { "type": "http", "url": "${MCP_URL}" }
  }
}`

const FAQ = [
  ['How do I connect an agent?', `Point it at ${MCP_URL}. The MCP server is open: no key, read-only, 60 requests a minute. Load the agent skill so it reads the record the way it is meant to be read.`],
  ['Do I need a key?', 'Not for the MCP server. The raw API is by key: write and say what you are building; the answer comes from a person.'],
  ['What can’t I read?', 'Any one person’s life story, rules, beliefs or private words. The crowd is published as a crowd.'],
  ['Is it a trading signal?', 'No. The record prints how often the crowd’s daily call was right, neutral days left out, beside the money against simply holding. Read it as research.'],
] as const

function Chip({ title, sub, dark = false, dashed = false, mark }: { title: string; sub?: string; dark?: boolean; dashed?: boolean; mark?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-none border-[1.5px] px-4 py-2.5 text-center ${dashed ? 'border-dashed' : ''} ${
        dark ? 'border-ink bg-ink text-paper' : 'border-ink bg-panel text-ink'
      } ${mark ? 'pl-2' : ''}`}
    >
      {mark && <img src={mark} alt="" width={30} height={30} className="size-[30px] shrink-0" />}
      <span className={`flex flex-col ${mark ? 'items-start text-left' : 'items-center'}`}>
        <span className="text-[14.5px] font-semibold">{title}</span>
        {sub && <span className="num text-[11px] opacity-75">{sub}</span>}
      </span>
    </span>
  )
}

const Down = () => <span aria-hidden className="mx-auto block h-6 w-0.5 bg-ink" />

export function Kirke() {
  usePageMeta(
    'Kirke and MCP',
    'KZAI’s record is open to agents: an open MCP server, an agent skill and a read-only API. Kirke, a behavioural finance research publication, studies it beside real market data.',
  )
  const latest = useApi<CrowdLatest>(`/crowd/latest/${SYMBOL}`)
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${SYMBOL}/${date}` : null)
  const paper = useApi<Newspaper>(date ? `/newspaper/${SYMBOL}/${date}` : null)
  const record = useApi<CrowdRecord>(`/crowd/record/${SYMBOL}`)
  const people = useApi<People>(`/crowd/people/${SYMBOL}`)
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`)
  const [open, setOpen] = useState(0)

  // yesterday's lead story, ranked the way the newspaper page ranks it
  let lead: { label: string; headline: string; n: number } | null = null
  if (paper.status === 'ok' && day.status === 'ok') {
    const cites = citationsBySection(day.data)
    const order = NEWSPAPER_SECTIONS.map((s) => s.id)
    const top = Object.entries(paper.data.digest)
      .filter(([, t]) => !!t)
      .map(([id, t]) => ({ id, headline: paper.data.headlines?.[id]?.headline ?? splitSection(t as string).headline, n: quoters(cites.get(id)).length }))
      .sort((a, b) => b.n - a.n || order.indexOf(a.id) - order.indexOf(b.id))[0]
    if (top) lead = { label: NEWSPAPER_SECTIONS.find((s) => s.id === top.id)?.label ?? top.id, headline: top.headline, n: top.n }
  }
  const rec = record.status === 'ok' ? record.data.record : null
  const calls = rec && score.status === 'ok' ? (score.data.crowds.find((c) => c.population_id === rec.population_id)?.directional ?? null) : null
  const crowd = people.status === 'ok' ? people.data.people : null
  const whales = crowd?.filter((p) => p.archetype === 'whale_accumulator') ?? []
  const total = crowd?.reduce((s, p) => s + (p.equity_usd ?? 0), 0) ?? 0
  const whaleMoney = whales.reduce((s, p) => s + (p.equity_usd ?? 0), 0)

  return (
    <>
      <section aria-labelledby="kirke-h" className="bg-black text-paper">
        <Container>
          <div className="flex flex-wrap items-center gap-10 py-14 sm:py-20">
            <div className="flex flex-[1_1_520px] flex-col gap-5">
              <p className="num text-[13px] font-medium uppercase tracking-[0.08em]">Kirke &amp; MCP</p>
              <h1 id="kirke-h" className="text-[38px] leading-[1.04] sm:text-6xl lg:text-[72px]">
                Agents can read the crowd too.
              </h1>
              <p className="max-w-2xl text-lg leading-relaxed sm:text-xl">
                KZAI’s record is open to agents: an open MCP server, no key needed, and a read-only API. <KirkeLink>Kirke</KirkeLink>, a behavioural finance research
                publication, studies it beside real on-chain, ETF, derivatives and macro data.
              </p>
              <div className="flex flex-wrap gap-3 pt-1">
                <LinkButton href="#ways" variant="light">
                  Connect the MCP server
                </LinkButton>
                <LinkButton href={mail('KZAI API access')} variant="ghostLight">
                  Ask for API access
                </LinkButton>
                <LinkButton href={SITE.kirkeUrl} target="_blank" rel="noopener noreferrer" variant="ghostLight">
                  Visit Kirke ↗
                </LinkButton>
              </div>
            </div>
            <KirkeLink className="mx-auto block w-full max-w-[220px] flex-[0_1_320px] sm:max-w-[320px]">
              <img src={KIRKE_MARK} alt="Visit Kirke" width={320} height={320} className="h-auto w-full" />
            </KirkeLink>
          </div>
        </Container>
      </section>

      <Section id="reads" eyebrow="What an agent can read" title="Four things, read-only." lede="Everything an agent reads is what this site shows. Nothing can be written, and nothing is invented: a missing value comes back as missing.">
        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <Reveal className="h-full">
            <ReadCard title="The paper" body="Every morning’s paper, section by section, with its headlines and how many people quoted each part.">
              {lead && (
                <Sample>
                  <span className="num text-[10.5px] font-semibold uppercase tracking-[0.04em] text-signature">
                    {lead.label}
                    {lead.n > 0 && ` · quoted by ${lead.n}`}
                  </span>
                  <span className="font-display text-base font-light leading-snug text-ink">{lead.headline}</span>
                </Sample>
              )}
            </ReadCard>
          </Reveal>
          <Reveal delay={0.04} className="h-full">
            <ReadCard title="The day" body="What the crowd said and what it did, counted by temperament: reads, orders and why they were placed, flows and the verdict.">
              {day.status === 'ok' && (
                <Sample>
                  <span className="font-display text-base font-light leading-snug text-ink">{dayLine(day.data)}</span>
                  <span className="num text-[11.5px] text-ink-faint">
                    net flow {usdSigned(day.data.run.net_flow_usd)} · verdict {day.data.run.verdict}
                  </span>
                </Sample>
              )}
            </ReadCard>
          </Reveal>
          <Reveal delay={0.08} className="h-full">
            <ReadCard title="The record" body="Every day marked to the real close that followed, per crowd version, with every rate beside its n.">
              {rec && (
                <Sample>
                  <span className="font-display text-base font-light leading-snug text-ink">
                    Crowd {pctSigned(rec.crowd_pnl_pct)} · holding {pctSigned(rec.buy_and_hold_pct)}
                  </span>
                  <span className="num text-[11.5px] text-ink-faint">
                    {calls && calls.n > 0 ? `right on ${calls.hits} of ${calls.n} calls · neutral days not counted` : `${rec.n_days_scored} days scored`}
                  </span>
                </Sample>
              )}
            </ReadCard>
          </Reveal>
          <Reveal delay={0.12} className="h-full">
            <ReadCard title="The crowd" body="How the population is made up: temperaments, money by kind, risk limits as distributions, who listens to whom.">
              {crowd && whales.length > 0 && total > 0 && (
                <Sample>
                  <span className="font-display text-base font-light leading-snug text-ink">
                    {whales.length} whales: {((whales.length / crowd.length) * 100).toFixed(0)}% of the people, {((whaleMoney / total) * 100).toFixed(0)}% of the money
                  </span>
                  <span className="num text-[11.5px] text-ink-faint">
                    {crowd.length} people · {new Set(crowd.map((p) => p.archetype)).size} temperaments
                  </span>
                </Sample>
              )}
            </ReadCard>
          </Reveal>
        </div>
        <p className="mt-5 rounded-xl border-[1.5px] border-dashed border-terracotta-deep bg-panel px-4 py-3.5 text-[15px] leading-relaxed text-ink">
          <b>What it can’t read:</b> any one person’s life story, rules, beliefs or private words. The crowd is published as a crowd.
        </p>
      </Section>

      <Section id="ways" eyebrow="Three ways in" title="Read it, call it, or read Kirke." className="border-t border-hair">
        <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <Reveal className="h-full min-w-0">
            <div className="flex h-full min-w-0 flex-col gap-4 rounded-none bg-ink p-5 text-paper sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <span className="font-display text-[26px] font-light">MCP server</span>
                <Status tone="live">LIVE</Status>
              </div>
              <p className="text-[15px] leading-relaxed text-paper-dim">
                The same record as tools any agent can call, from Claude, Cursor or your own. Open: no key, read-only, 60 requests a minute. One line of config,
                no code.
              </p>
              <div className="flex min-w-0 flex-col gap-1.5">
                <span className="num text-[10.5px] uppercase tracking-[0.08em] text-[#8f8578]">address</span>
                <code className="num break-all text-[15px] text-sea-light">{MCP_URL}</code>
              </div>
              <div className="flex flex-col">
                <span className="num pb-1 text-[10.5px] uppercase tracking-[0.08em] text-[#8f8578]">tools</span>
                {TOOLS.map(([n, d]) => (
                  <div key={n} className="flex flex-col gap-0.5 border-b border-paper/15 py-2.5 sm:grid sm:grid-cols-[176px_minmax(0,1fr)] sm:gap-3.5">
                    <span className="num text-[13px] text-sea-light">{n}</span>
                    <span className="text-sm text-paper-dim">{d}</span>
                  </div>
                ))}
                <p className="pt-2.5 text-[13px] leading-relaxed text-paper-dim">{TOOLS_NOTE}</p>
              </div>
              <div className="flex min-w-0 flex-col gap-1.5">
                <span className="num text-[10.5px] uppercase tracking-[0.08em] text-[#8f8578]">claude code</span>
                <pre className="num overflow-x-auto rounded-none border border-paper/15 bg-transparent px-4 py-3.5 text-[12.5px] leading-relaxed text-paper">{CLAUDE_CODE}</pre>
              </div>
              <div className="flex min-w-0 flex-col gap-1.5">
                <span className="num text-[10.5px] uppercase tracking-[0.08em] text-[#8f8578]">json config · cursor, .mcp.json and others</span>
                <pre className="num overflow-x-auto rounded-none border border-paper/15 bg-transparent px-4 py-3.5 text-[12.5px] leading-relaxed text-paper">{SNIPPET}</pre>
              </div>
              <p className="text-[14px] leading-relaxed text-paper-dim">
                The agent skill tells your agent how to connect, what each tool returns, how to read the record and what not to do with it.
              </p>
              <LinkButton href={SKILL_URL} download="SKILL.md" variant="light" className="self-start">
                Download the agent skill
              </LinkButton>
            </div>
          </Reveal>
          <div className="flex min-w-0 flex-col gap-3.5">
            <Reveal className="flex-1">
              <div className="flex h-full flex-col gap-3 rounded-none border border-hair p-5">
                <div className="flex items-center justify-between gap-3">
                  <span className="font-display text-[24px] font-light text-ink">Read-only API</span>
                  <Status tone="live">LIVE</Status>
                </div>
                <p className="text-[14.5px] leading-relaxed text-ink-soft">The record over HTTPS, by key, rate-limited, for your own code. The MCP server reads the same record.</p>
                <div className="num flex flex-col gap-1 text-[12.5px] text-ink-soft">
                  <span>· read-only, nothing can be written</span>
                  <span>· missing values come back as null</span>
                </div>
                <LinkButton href={mail('KZAI API access')} className="mt-auto self-start !min-h-11 text-[15px]">
                  Ask for a key
                </LinkButton>
              </div>
            </Reveal>
            <Reveal delay={0.05} className="flex-1">
              <div className="flex h-full flex-col gap-3 border border-paper/15 bg-black p-5 text-paper">
                <div className="flex flex-wrap items-center gap-3">
                  <img src={KIRKE_MARK} alt="" width={52} height={52} className="size-[52px] shrink-0" />
                  <div className="flex min-w-0 flex-col">
                    <KirkeLink className="font-display text-[24px] font-light underline-offset-4 hover:underline">Kirke ↗</KirkeLink>
                    <span className="text-[13px] text-[#f6dccd]">The research publication</span>
                  </div>
                  <span className="ml-auto">
                    <Status tone="live">WEEKLY · LIVE</Status>
                  </span>
                </div>
                <p className="text-[14.5px] leading-relaxed text-[#f6dccd]">
                  Real markets. Simulated investors. Behavioural finance. Kirke studies the daily record of KZAI’s 38 simulated investors, not real ones,
                  beside real on-chain, ETF, derivatives and macro data. Kirke Weekly is its behavioural finance research letter. Leave a question with your email on kirkeai.org: a person reads every one and
                  gets back within two days. Nothing is answered automatically. No investment advice.
                </p>
                <a href={`${SITE.kirkeUrl}/weekly`} target="_blank" rel="noopener noreferrer" className="num mt-auto text-[13px] font-semibold text-paper underline-offset-4 hover:underline">
                  kirkeai.org/weekly →
                </a>
              </div>
            </Reveal>
          </div>
        </div>
      </Section>

      <Section id="family" eyebrow="From the Odyssey" title="A research lab, a publication and a seer." className="border-t border-hair">
        <div className="grid gap-2 md:grid-cols-3">
          {FAMILY.map((f, i) => (
            <Reveal key={f.name} delay={i * 0.05} className={`flex gap-4 border-l-[3px] px-5 py-4 ${i === 0 ? 'border-ink' : 'border-hair'}`}>
              <img src={f.mark} alt="" width={44} height={44} className="size-11 shrink-0" />
              <div className="flex flex-col gap-1">
                <span className="flex items-baseline gap-2.5">
                  <span className="font-display text-[22px] font-light text-ink">
                    {f.name === 'Kirke' ? <KirkeLink className="underline-offset-4 hover:underline">Kirke ↗</KirkeLink> : f.name}
                  </span>
                  <span className="num text-[11px] uppercase tracking-[0.06em] text-signature">{f.status}</span>
                </span>
                <span className="text-[13px] text-ink-faint">{f.role}</span>
                <span className="text-[14.5px] leading-relaxed text-ink-soft">{f.body}</span>
                {'href' in f && (
                  <a href={f.href} target="_blank" rel="noopener noreferrer" className="num text-[13px] font-semibold text-signature hover:underline">
                    kirkeai.org/weekly
                  </a>
                )}
              </div>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        id="fit"
        eyebrow="How the pieces fit"
        title="KZAI is the population layer. Everything else reads from it."
        lede="KZAI stays a research layer: it publishes what a simulated population did and how it scored. What is built on it, Kirke among them, is separate and speaks for itself."
        className="border-t border-hair"
      >
        <Reveal>
          <div className="flex flex-col items-center rounded-none border border-hair px-4 py-6 sm:px-6">
            <div className="flex flex-wrap justify-center gap-2">
              <Chip title="Bitcoin" sub="live" dark mark="/coins/btc.svg" />
              <Chip title="Ethereum" sub="live · altcoin" dark mark="/coins/eth.svg" />
              <Chip title="Starknet" sub="live · altcoin" dark mark="/coins/strk.svg" />
            </div>
            <Down />
            <div className="flex max-w-xl flex-col items-center gap-1.5 rounded-none bg-sea px-5 py-4 text-center text-paper">
              <img src={CREW_MARK} alt="" width={40} height={40} className="size-10" />
              <span className="num text-[11px] tracking-[0.08em] text-sea-light">KZAI · THE SHIP AND ITS PEOPLE</span>
              <span className="font-display text-[20px] font-light">The population layer</span>
              <span className="text-[13.5px] text-paper-dim">People with memories and habits · one run a day after the close · code does the maths · append-only record</span>
            </div>
            <Down />
            <div className="flex flex-wrap justify-center gap-2">
              <Chip title="Read-only API" sub="live" />
              <Chip title="MCP server" sub="live" />
            </div>
            <Down />
            <div className="flex flex-wrap justify-center gap-2">
              <span className="inline-flex items-center gap-2 bg-black py-2 pl-2 pr-4 text-paper">
                <img src={KIRKE_MARK} alt="" width={30} height={30} className="size-[30px] shrink-0" />
                <span className="flex flex-col text-left">
                  <span className="text-[14.5px] font-semibold">Kirke</span>
                  <span className="num text-[11px] opacity-80">the research publication</span>
                </span>
              </span>
              <Chip title="Tiresias" sub="the seer · scores agents from outside" dashed mark={TIRESIAS_MARK} />
              <Chip title="Your agent" sub="researchers and builders" />
            </div>
          </div>
        </Reveal>
      </Section>

      <Section id="faq" eyebrow="Questions" title="Before you write." className="border-t border-hair">
        <div className="border-t border-hair">
          {FAQ.map(([q, a], i) => (
            <div key={q} className="border-b border-hair">
              <button type="button" onClick={() => setOpen(open === i ? -1 : i)} aria-expanded={open === i} className="flex min-h-11 w-full items-center justify-between gap-4 py-5 text-left">
                <span className="font-display text-[19px] font-light text-ink sm:text-[21px]">{q}</span>
                {open === i ? <Minus size={20} className="shrink-0 text-signature" aria-hidden /> : <Plus size={20} className="shrink-0 text-signature" aria-hidden />}
              </button>
              {open === i && <p className="mb-5 max-w-3xl text-base leading-relaxed text-ink-soft">{a}</p>}
            </div>
          ))}
        </div>
      </Section>
    </>
  )
}
